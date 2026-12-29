"""Measure separation of two areas from existing public-tutorial aggregates only.

Y denotes display-referred weighted RGB. C uses the channel spread of the
regional mean. A minus B throughout. Bounds are conservative interval arithmetic
on the reported extrema, not estimates of measurement uncertainty. Pass the
existing response directory, or place this script next to ../response.
"""
import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "response"
RECORDS = json.loads((ROOT / "recordings/holds.json").read_text(encoding="utf-8"))
ENDPOINTS = json.loads((ROOT / "recordings/results.json").read_text(encoding="utf-8"))
PANELS = json.loads((ROOT / "recordings/panels.json").read_text(encoding="utf-8"))
NIGHT = json.loads((ROOT / "lighting-check/measurements.json").read_text(encoding="utf-8"))


def separation(clip, step, first, second, field="Y"):
    i = ["Y", "C", "R-B", "G-(R+B)/2"].index(field)
    t, = [s for s in RECORDS[clip] if s["step"] == step]
    conf = PANELS[clip]["steps"][step - 1]
    endpoint = ENDPOINTS[clip]["steps"][step - 1]
    if (conf["control"] != t["control"] or endpoint["control"] != t["control"]
            or conf["path"][0] != [t["zero"], 0] or t["zero"] not in conf["startSamples"]):
        raise ValueError((clip, step, "inconsistent label or reference"))
    # Endpoint changes in results.json have two decimals, sampled bounds three.
    # Do not use sequence.json's mean per-pixel channel range for regional C.
    ref, last = endpoint["frames"]
    if t["zero"] != ref or last not in t["holds"][-1]["frames"]:
        raise ValueError((clip, step, "no common endpoint"))
    for key in (first, second):
        r, g, b, y, c, _ = endpoint["change"][key]
        change = [y, c, r-b, g-(r+b)*0.5][i]
        low, high = t["holds"][-1]["regions"][key][i][1:3]
        if change < low - 0.011 or change > high + 0.011:
            raise ValueError((clip, step, key, field, "endpoint outside sampled range"))
    base = {"value": 0, "frames": conf["startSamples"], "regions": t["base"]}
    lines = []
    for hold in [base, *t["holds"]]:
        def level(which):
            m = t["anchor"][which][i]
            return [m + n for n in hold["regions"][which][i][:3]]
        a, b = level(first), level(second)
        # The extrema need not be simultaneous. Median(a)-median(b) need not
        # equal median(a-b). Values are relative to the anchor of this step.
        values = [a[0], b[0], a[0]-b[0], a[1]-b[2], a[2]-b[1]]
        lines.append([hold["value"], hold["frames"], *[round(n, 5) for n in values]])
    return dict(id=f"V-{clip}-{step}", control=t["control"], field=field, first=first, second=second, readings=lines)


def night():
    # Retain a separate scale. Use the difference between spatial medians in
    # two public screenshots. Do not mix in the median of pixel differences.
    r = NIGHT["street"]["regions"]
    def pair(a, b):
        return [round(i-j, 4) for i, j in zip(r[a]["y"], r[b]["y"])]
    return {"面部−左侧玻璃": pair("面部", "左侧玻璃"),
            "门上纸牌−上衣": pair("门上纸牌", "上衣"),
            "黄色灯笼−面部": pair("黄色灯笼", "面部"),
            "白灯中央−面部": pair("白灯中央", "面部")}


def run():
    rows = []
    for clip, steps, pairings in (
        ("hat", (1, 2, 3, 4), [("shirt", "face"), ("sky", "shirt")]),
        ("duo", (2, 3, 4), [("fabric", "shade"), ("hand", "shade")]),
        ("blossom", (3, 4, 5, 6), [("leaf", "petal"), ("leaf", "petal", "C"), ("palm", "petal", "C")]),
        ("sunset", (2, 3, 4, 5, 7), [("haze", "roof"), ("cloud", "haze", "R-B")]),
        ("flower", (1, 2, 3), [("orchid", "bud"), ("orchid", "bud", "C")]),
    ):
        for pair in pairings:
            rows.extend(separation(clip, s, *pair) for s in steps)
    return {"fields": ["slider", "frames", "first", "second", "gap", "lower", "upper"],
            "recordings": rows, "nightScreenshotGaps": night()}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, separators=(",", ":")))
