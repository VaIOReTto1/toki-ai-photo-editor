"""Verify public still-image identity, without inferring any photographic response."""
import argparse, hashlib, json, re, struct, subprocess, time
from pathlib import Path
from urllib.parse import urlsplit

path=Path(__file__).resolve().parent
data=json.loads((path/'ui.json').read_text())
parser=argparse.ArgumentParser()
group=parser.add_mutually_exclusive_group()
group.add_argument('--fetch',action='store_true')
group.add_argument('--folder',type=Path)
args=parser.parse_args()
rows=data['still']+[data['official']]
assert [row['step'] for row in rows[:3]]==['6-1','6-2','6-3']
assert len({row['sha256'] for row in rows})==4
for row in rows:
 u=urlsplit(row['url'])
 assert u.scheme=='https' and u.netloc in ('dcimg1.dcinside.com','xiuxiu-pro.meitudata.com')
 assert re.fullmatch('[0-9a-f]{64}',row['sha256'])
 assert len(row['size'])==2 and 0<row['bytes']<1500000
 if args.folder:
  b=(args.folder/(row.get('step','official')+'.png')).read_bytes()
 elif args.fetch:
  time.sleep(.75)
  b=subprocess.run(['curl','-fsS','--proto','=https','--max-time','25','--max-filesize','1500000',row['url']],stdout=subprocess.PIPE,check=True).stdout
 else:
  continue
 assert b[:8]==b'\x89PNG\r\n\x1a\n'
 assert list(struct.unpack('>II',b[16:24]))==row['size']
 assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
print('OK',len(rows),'images' if args.folder or args.fetch else 'manifest entries')
