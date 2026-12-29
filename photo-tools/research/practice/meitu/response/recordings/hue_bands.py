#!/usr/bin/env python3
"""Audit responses in groups of screen colors. Reads only original silent streams."""
import argparse
import json
from pathlib import Path

import numpy as np

from analysis import WINDOW, Y, check_stream, gradients, match
from measure import HERE

NAMES = ("hat", "flower", "blossom")
MIN_N, MIN_TILES, MIN_PHASE = 160, 8, 24


def ych(rgb):
    """Encoded luma proxy, channel range, HSV/HSL hue of each 4x4 mean RGB."""
    r, g, b = rgb.T
    c = np.ptp(rgb, axis=1)
    h = np.choose(rgb.argmax(axis=1), [g-b, b-r, r-g]) / np.maximum(c, 1e-9)
    h = ((h + 2 * rgb.argmax(axis=1)) * 60) % 360
    return np.stack([rgb @ Y, c, h], axis=-1)


def delta(a, b):
    d = b - a
    d[:, 2] = (d[:, 2] + 180) % 360 - 180
    return d


def groups(z):
    h = (np.floor((z[:, 2] + 15) / 30).astype(int) % 12) * 30
    return np.where(z[:, 1] < 16, -1, h)


def grid(key):
    _, _, w, h = WINDOW[key]
    rows, cols = (h // 8) * 2, (w // 8) * 2
    y, x = np.indices((rows, cols)).reshape(2, -1)
    phase = (y % 2) * 2 + x % 2
    tile = (y // 8) * cols + (x // 8)
    return rows, cols, phase, tile


def decode(key, source, path):
    """Use the same stream verification and RGB decoder as the regional analysis."""
    steps = [s for s in source["steps"] if s["control"].startswith("HSL-")]
    opening = source["steps"][0]
    ids = sorted(set(opening["startSamples"]) |
                 {f for s in steps for end in ("startSamples", "endSamples") for f in s[end]})
    requested = dict(source, steps=[{"path": [[f]]} for f in ids])
    box = WINDOW[key]
    x, y = box[:2]
    rows, cols, _, _ = grid(key)
    frames, alignment = {}, []
    for frame, rgb in check_stream(requested, path):
        grad = gradients(rgb, box)
        if frame == ids[0]:
            anchor = grad
        dx, dy, same, second = match(anchor, grad)
        if (dx, dy) != (0, 0) or same <= second:
            raise ValueError(f"Recheck registration of {frame} against {ids[0]}: {dx,dy,same,second}")
        alignment.append(same)
        pixels = rgb[y:y + rows*4, x:x + cols*4]
        frames[frame] = pixels.reshape(rows, 4, cols, 4, 3).mean((1, 3)).reshape(-1, 3)
    return steps, frames, [ids[0], len(ids), min(alignment)]


def supported(mask, phase, tile):
    return (mask.sum() >= MIN_N and np.bincount(phase[mask], minlength=4).min() >= MIN_PHASE
            and np.unique(tile[mask]).size >= MIN_TILES)


def row(mask, d, drift, safe_h, phase, tile):
    """Counts and response with phase, drift, median and equal-tile checks."""
    if not supported(mask, phase, tile):
        return None
    h = mask & safe_h
    result = [int(mask.sum()), int(np.unique(tile[mask]).size), int(h.sum())]
    for ch, keep in enumerate((mask, mask, h)):
        if ch == 2 and not supported(keep, phase, tile):
            result.append(None)
            continue
        signal = d[keep, ch]
        avg = signal.mean()
        p = phase[keep]
        spatial = np.max(np.abs(np.bincount(p, weights=signal)/np.bincount(p) - avg))
        # Drift is measured on the same fixed group. No sorting by the final color.
        temporal = max(np.ptp(part[:, keep, ch].mean(axis=1)) for part in drift)
        # Group means can be driven by one flat area. Also count each occupied tile once.
        ids = tile[keep]
        counts = np.bincount(ids)
        active = counts > 0
        by_tile = np.bincount(ids, weights=signal)[active] / counts[active]
        metrics = (avg, spatial, temporal, np.median(signal), by_tile.mean())
        result.append([round(float(x), 2) + 0.0 for x in metrics])
    return result


def series(tag, base, stats, include_joint=False):
    """Group response by colors before this step, at entry or in the opening frame."""
    bins = groups(base)
    main, joint, inner = [], [], []
    light = np.digitize(base[:, 0], [96, 160])
    color = np.digitize(base[:, 1], [40, 80])
    for hue in np.unique(bins).tolist():
        keep = bins == hue
        r = row(keep, *stats)
        if r is None:
            continue
        main.append([hue, *r])
        if hue >= 0:
            central = (np.abs((base[:, 2] - hue + 180) % 360 - 180) <= 10)
            tight = keep & central & (base[:, 1] >= 24)
            r = row(tight, *stats)
            if r is not None:
                inner.append([hue, *r])
        if include_joint:
            for code in np.unique((3 * light + color)[keep]).tolist():
                y, c = divmod(code, 3)
                r = row(keep & (light == y) & (color == c), *stats)
                if r is not None:
                    joint.append([hue, y, c, *r])
    result = {tag: main, tag + "Core": inner}
    if include_joint:
        result["joint"] = joint
    return result


def migrations(entry, pre, stats):
    """Split the same entry colors by their current appearance for paired comparisons."""
    source, target = groups(entry), groups(pre)
    out = []
    for h in np.unique(source).tolist():
        cohort = source == h
        for t in np.unique(target[cohort]).tolist():
            r = row(cohort & (target == t), *stats)
            if r is not None:
                out.append([h, t, *r])
    return out


def balance_red(entry, pre, stats):
    """Compare two histories inside the present red group in the blossom recording."""
    d, drift, _, phase, tile = stats
    src, now = groups(entry), groups(pre)
    angle = (pre[:, 2] + 180) % 360 - 180
    values = np.column_stack((pre[:, :2], angle, d[:, :2]))
    result = []
    for degrees, width in [(5, 16), (2, 8), (1, 6)]:
        # Index small cells in the present h,Y',C distribution around red.
        cell = ((angle + 15) // degrees * 4096 + pre[:, 0] // width * 64
                + pre[:, 1] // width).astype(int)

        def compare(omit):
            keep = (now == 0) & (phase != omit)
            masks = [keep & (src == h) for h in (0, 30)]
            shared = np.intersect1d(cell[masks[0]], cell[masks[1]])
            masks = [m & np.isin(cell, shared) for m in masks]
            ids = [np.searchsorted(shared, cell[m]) for m in masks]
            common = np.minimum(*[np.bincount(idx) for idx in ids])
            if common.sum() < MIN_N:
                return None
            summaries = []
            for m, idx in zip(masks, ids):
                if np.unique(tile[m]).size < MIN_TILES or (omit < 0 and not supported(m, phase, tile)):
                    return None
                weights = common[idx] / np.bincount(idx)[idx]
                weights = weights / weights.sum()
                estimate = weights @ values[m]
                # Reuse the same weights for equal-reading checks at both ends.
                noise = np.max([np.ptp(weights @ part[:, m, :2], axis=0) for part in drift], axis=0)
                summaries.append([int(m.sum()), int(np.unique(tile[m]).size),
                                  *np.round(estimate, 2).tolist(), *np.round(noise, 2).tolist()])
            return [int(shared.size), int(common.sum()), summaries]

        all_phases = compare(-1)
        if all_phases is None:
            continue
        omitted = [compare(p) for p in range(4)]
        result.append({"width": [degrees, width], "matched": all_phases,
                       "omitPhase": omitted})
    return result


def analyze(key, source, path):
    steps, frames, registration = decode(key, source, path)
    rows, cols, phase, tile = grid(key)

    def state(ids):
        return ych(np.median([frames[i] for i in ids], axis=0))

    first = source["steps"][0]["startSamples"]
    opening = state(first)
    out = {"window": WINDOW[key], "grid": [rows, cols], "alignment": registration,
           "openingFrames": first, "steps": []}
    for step in steps:
        i, j = step["path"][0][0], step["path"][-1][0]
        starts, ends = step["startSamples"], step["endSamples"]
        a, b = state(starts), state(ends)
        if step == steps[0] or (key == "flower" and i == 844):
            entry, panel = a, i
        d = delta(a, b)
        safe = (a[:, 1] >= 16) & (b[:, 1] >= 16)
        drift = [np.stack([delta(base, ych(frames[f])) for f in ids])
                 for base, ids in [(a, starts), (b, ends)]]
        stats = (d, drift, safe, phase, tile)
        r = {"control": step["control"], "at": [i, j], "end": step["path"][-1][1],
             "lastReading": step["lastReading"], "panelFrame": panel,
             **series("pre", a, stats, True), **series("opening", opening, stats)}
        r["openingFlow"] = migrations(opening, a, stats)
        if i != panel:
            r.update(series("entry", entry, stats))
            r["flow"] = migrations(entry, a, stats)
            if key == "blossom":
                r["redBalance"] = balance_red(entry, a, stats)
        out["steps"].append(r)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in NAMES:
        p.add_argument("--" + key, type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    sources = json.loads((HERE / "panels.json").read_text(encoding="utf-8"))
    out = {key: analyze(key, sources[key], getattr(args, key).resolve())
           for key in NAMES if getattr(args, key)}
    if not out:
        p.error("Specify at least one original silent recording")
    if args.check:
        expected = json.loads(Path(__file__).with_name("hue-bands.json").read_text(encoding="utf-8"))
        for key, result in out.items():
            if result != expected[key]:
                raise ValueError(f"{key}: recheck input, decoder and numpy version")
            print(key, "matches", len(result["steps"]), "steps")
    else:
        print(json.dumps(out, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
