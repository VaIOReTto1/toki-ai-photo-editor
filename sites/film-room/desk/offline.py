"""Start one local, non-publishing desk session on a user-supplied JPEG/PNG."""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import time

from PIL import Image
import review_photo as review


def start(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError("请选择可读取的单张照片")
    with path.open('rb') as f:
        data = f.read(200 * 1024 * 1024 + 1)
    if len(data) > 200 * 1024 * 1024:
        raise ValueError("单张文件超过 200 MiB")
    from io import BytesIO
    with Image.open(BytesIO(data)) as im:
        if im.format not in ('JPEG','PNG') or getattr(im, 'n_frames', 1)!=1 or im.mode!='RGB':
            raise ValueError("离线入口仅接收标准 RGB JPEG 或 PNG")
        if review.evidence.profile_kind(im) not in ('srgb','p3'):
            raise ValueError("色彩配置需核实")
        if im.format=='PNG' and data[24] != 8:
            raise ValueError("只接受 8 位 PNG")
        im.verify()
    now = time.time()
    group = datetime.fromtimestamp(now,timezone(timedelta(hours=8))).strftime('%Y-%m-%d.%H')
    folder = review.ROOT / group
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    if folder.is_symlink() or folder.resolve().parent != review.ROOT.resolve():
        raise ValueError('临时目录路径异常')
    d = Path(tempfile.mkdtemp(prefix='offline-',dir=folder))
    # Only a local working copy. Never read or generate a job reference or owner.
    with (d/'original').open('xb') as f:
        f.write(data)
    meta = dict(id=d.name,group=group,number=1,sha=review.digest(d/'original'),
                size=len(data),expires=now+6*3600,offline=True)
    review.save(d/'info.json',meta,meta['expires'])
    review.run(d,'start')
    return d


def external(folder, name):
    """Build a blank, file-bound manual journal for an external renderer."""
    d=Path(folder).resolve()
    review.run(d,'show')
    if Path(name).suffix.lower() not in ('.jpg','.png'):
        raise ValueError('候选文件请使用 jpg 或 png')
    result=review.file(d,name)
    meta=review.read(d,'info.json')
    journal=dict(version=1,source=meta['sha'],result=review.digest(result),
                 tool='',toolVersion='',steps=[
                     dict(n=1,area='',reason='',action='',parameters={},decision='keep'),
                     dict(n=2,area='all',reason='',action='export',parameters={},decision='keep')])
    dest=d/(name+'.steps.json')
    with dest.open('x',encoding='utf-8') as f:
        json.dump(journal,f,ensure_ascii=False,indent=2)
    return dest


if __name__=='__main__':
    os.umask(0o077)
    ap=argparse.ArgumentParser(description=__doc__)
    op=ap.add_subparsers(dest='cmd',required=True)
    op.add_parser('start').add_argument('source')
    journal=op.add_parser('external')
    journal.add_argument('folder')
    journal.add_argument('name')
    args=ap.parse_args()
    try:
        print(start(args.source) if args.cmd=='start' else external(args.folder,args.name))
    except (ValueError,OSError,KeyError) as exc:
        ap.error(str(exc))
