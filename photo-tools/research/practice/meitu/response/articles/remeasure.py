"""核对 mobile-cases.json 的截图与区域记录。默认离线检查结构，不保存图片。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys


SOURCE = re.compile(r"https://(?:bj\.bcebos\.com/exp-picture/|exp-picture\.cdn\.bcebos\.com/)[0-9a-f]{40}\.jpg")
HERE = Path(__file__).resolve().parent


def check(valid, label):
    if not valid:
        raise ValueError(label)


def jobs(case):
    """每幅图单独验证，可避免因截图重复而漏掉标错的链接。"""
    cid = case["id"]
    fdict = {f["figure"]: f for f in case["figures"]}
    check(len(fdict) == len(case["figures"]), cid + " 图序重复")
    for pair in case["comparisons"]:
        check(pair["from"] in fdict and pair["to"] in fdict, cid + " 缺配图")
        check(pair["from"] < pair["to"] and pair["grade"] in ("A", "B", "C", "X"), cid + " 图序或证据级别错误")
    regions = {i: [] for i in fdict}
    for group in case["regions"]:
        nums = group["figures"]
        check(nums and len(set(nums)) == len(nums) and set(nums) <= set(fdict), cid + " 取样图序错误")
        for patch in group["patches"]:
            check(len(nums) == len(patch["samples"]), cid + " 取样数不符")
            for i, expected in zip(nums, patch["samples"]):
                left, top, right, bottom = patch["rect"]
                check(0 <= left < right <= fdict[i]["width"] and
                      0 <= top < bottom <= fdict[i]["height"], cid + " 坐标越界")
                check(len(expected) == 5 and all(0 <= x <= 255 for x in expected), cid + " 数值越界")
                check(all(item[0] != patch["name"] for item in regions[i]), cid + " 同图取样项重复")
                regions[i].append((patch["name"], patch["rect"], expected))
    for i, f in fdict.items():
        check(SOURCE.fullmatch(f["src"]), cid + " 非公开原图路径")
        check(re.fullmatch(r"[0-9a-f]{64}", f["sha256"]), cid + " 缺校验值")
        yield cid, f, regions[i]


def measure(work):
    from PIL import Image
    import numpy as np
    cid, f, regions = work
    name = f"{cid} 图{f['figure']}"
    output = []
    try:
        raw = subprocess.check_output([
            "curl", "-q", "-fsS", "--proto", "=https", "--max-filesize", "5500000",
            "--max-time", "45", "--retry", "1", f["src"]
        ])
        check(hashlib.sha256(raw).hexdigest() == f["sha256"], "文件校验值已变，停止比对")
        with Image.open(BytesIO(raw)) as im:
            check(im.size == (f["width"], f["height"]), "图像尺寸已变")
            rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
            for label, (l, t, r, b), expected in regions:
                p = rgb[t:b, l:r]
                channels = (p @ [0.2126, 0.7152, 0.0722], np.ptp(p, axis=2), p[..., 0], p[..., 1], p[..., 2])
                values = [int(round(float(v.mean()))) for v in channels]
                check(values == expected, f"{label} 复测 {values}，记录 {expected}")
                output.append(label + str(values))
        return True, name + " 校验一致 " + " ".join(output)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        return False, name + " " + str(error)


def main():
    content = json.loads((HERE / "mobile-cases.json").read_text(encoding="utf-8"))
    ids = [c["id"] for c in content["cases"]]
    check(len(ids) == len(set(ids)), "场景编号重复")
    full = [item for c in content["cases"] for item in jobs(c)]
    grades = Counter(p["grade"] for c in content["cases"] for p in c["comparisons"])
    totals = dict(articles=len(ids),
                  effectArticles=sum(any(p["grade"] != "X" for p in c["comparisons"]) for c in content["cases"]),
                  figures=len(full), uniqueSHA256=len({f["sha256"] for _,f,_ in full}),
                  comparisons=sum(grades.values()), effects=sum(grades.values()) - grades["X"],
                  byGrade=dict(grades), patchReadings=sum(len(r) for _,_,r in full))
    check(totals == content["totals"], f"统计不一致，按逐图记录计为 {totals}")
    print("全表核对", totals, flush=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=ids, action="append", help="可重复指定场景")
    parser.add_argument("--fetch", action="store_true", help="只读公开截图并在内存复测，需要 curl、Pillow 和 NumPy")
    parser.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=2)
    args = parser.parse_args()
    work = [j for j in full if not args.case or j[0] in args.case]
    print("结构核对通过，图序数", len(work), "取样数", sum(len(j[2]) for j in work), flush=True)
    if not args.fetch:
        return 0
    ok = 0
    with ThreadPoolExecutor(args.workers) as pool:
        for success, msg in pool.map(measure, work):
            ok += int(success)
            print(msg, flush=True)
    print(f"原图校验及区域复测通过 {ok}/{len(work)}")
    return int(ok != len(work))


if __name__ == "__main__":
    sys.exit(main())
