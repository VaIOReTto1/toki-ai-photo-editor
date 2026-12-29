"""同底图定框对比。无参数只验证记录，--fetch 才访问清单中的公开配图。"""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess

DATA = Path(__file__).with_name("cross.json")


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_image(key, spec, old_root):
    from PIL import Image

    if old_root and spec["source"] in {"Tone35", "split", "New12"}:
        data = (old_root / (key + ".jpg")).read_bytes()
    else:
        data = subprocess.check_output([
            "curl", "-q", "-fsS", "--proto", "=https", "--max-time", "45",
            "--max-filesize", "5500000", "--retry", "1", spec["url"]])
    check(digest(data) == spec["sha256"], key + " file digest")
    pic = Image.open(BytesIO(data))
    check(list(pic.size) == spec["size"] and pic.format in {"JPEG", "PNG", "WEBP"}, key + " size")
    if "format" in spec:
        check(spec["format"] == pic.format, key + " format")
    spec["format"] = pic.format
    return pic.convert("RGB")


def inside(box, bounds):
    x, y, r, b = box
    return (all(type(v) is int for v in box) and bounds[0] <= x < r <= bounds[2]
            and bounds[1] <= y < b <= bounds[3])


def totals(pic, box):
    """Stored counts are exact RGB and pixelwise range sums, in that order."""
    rows = pic.crop(box).tobytes()
    r, g, b = (rows[i::3] for i in range(3))
    return [sum(r), sum(g), sum(b), sum(max(p) - min(p) for p in zip(r, g, b))]


def average(sums, n):
    r, g, b, d = sums
    return [(2126*r+7152*g+722*b)/(10000*n), d/n, r/n, g/n, b/n]


def show(case):
    first = case["base"][0]
    ends = [b for a,b in case["branches"]]
    print(case["scene"], "基线及各终点变化量 [Y′, D, R, G, B]", first, *ends)
    for name, (x,y,r,b) in case["patches"].items():
        n = (r-x)*(b-y)
        rows = case["sums"][name]
        base = average(rows[first], n)
        vals = [base] + [average([a-b for a,b in zip(rows[k],rows[first])], n) for k in ends]
        print(name, *[" ".join(f"{z:+.2f}" for z in row) for row in vals], sep=" | ")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="仅下载清单内图像至内存，核验文件及重新测量")
    parser.add_argument("--old-root", type=Path, help="旧库公开截图本地目录，需同时用 --fetch")
    parser.add_argument("--export", action="store_true", help="输出重算 JSON 到标准输出，不写文件")
    args = parser.parse_args()
    check(args.fetch or not (args.old_root or args.export), "需要 --fetch")
    rec = json.loads(DATA.read_text(encoding="utf8"))
    files = rec["files"]
    for k,f in files.items():
        check(re.fullmatch(r"[a-zA-Z0-9-]+",k) and f["source"] in rec["sources"], k)
        check(re.fullmatch(r"https://bj\.bcebos\.com/exp-picture/[a-f0-9]{40}\.jpg",f["url"]), k)
        check(re.fullmatch(r"[a-f0-9]{64}",f["sha256"]), k + " SHA-256")
        check(len(f["size"])==2 and all(type(v) is int and v>0 for v in f["size"]), k+" dimensions")
    all_keys = set()
    for c in rec["scenes"]:
        pairs = c["branches"]
        keys = list(dict.fromkeys(c["base"] + [k for pair in pairs + c["repeat"] for k in pair]))
        all_keys.update(keys)
        check(all(a in c["base"] and b not in c["base"] for a,b in pairs), "基线")
        rect = c["rect"]
        for k in keys:
            check(inside(rect,[0,0,*files[k]["size"]]),k + " 窗口")
        for name,box in c["patches"].items():
            check(inside(box,rect),name)
        if args.fetch:
            pics = {k:read_image(k,files[k],args.old_root) for k in keys}
            hashes = {k:digest(pic.crop(rect).tobytes()) for k,pic in pics.items()}
            sums = {name:{k:totals(pic,box) for k,pic in pics.items()} for name,box in c["patches"].items()}
            if args.export:
                c.update(rgb_sha256=hashes,sums=sums)
            else:
                check(c["rgb_sha256"] == hashes and c["sums"] == sums, c["scene"]+" 复测")
        hashes,sums = c["rgb_sha256"],c["sums"]
        check(set(hashes) == set(keys) and set(sums)==set(c["patches"]), c["scene"])
        for k,h in hashes.items():
            check(re.fullmatch(r"[a-f0-9]{64}",h),k)
        for name,(x,y,r,b) in c["patches"].items():
            check(set(sums[name])==set(keys),name)
            for k,t in sums[name].items():
                check(len(t)==4 and all(type(z) is int and 0<=z<=255*(r-x)*(b-y) for z in t),k)
                check(t[3]>=max(t[:3])-min(t[:3]),name+" D")
        for a,b in list(zip(c["base"], c["base"][1:])) + c["repeat"]:
            check(hashes[a]==hashes[b] and all(row[a]==row[b] for row in sums.values()),a+" != "+b)
        for a,b in pairs:
            check(hashes[a]!=hashes[b],a+" == "+b)
        if not args.export:
            show(c)
    check(set(files)==all_keys, "文件清单")
    if args.export:
        print(json.dumps(rec, ensure_ascii=False, indent=2))
    else:
        print("通过公开图像重测" if args.fetch else "通过本地记录校验，未读取图片")


if __name__ == "__main__":
    main()
