"""Digest the already decoded, licensed reference arrays, using the frozen sampler's definition."""
from pathlib import Path
import json, sys, re

def main(root):
    here=Path(__file__).resolve().parent
    sys.path.insert(0,str(here.parent/'selection'))
    from sample import stats
    inputs=json.load(sys.stdin)
    assert len(inputs)==900
    out={}
    for key,p in inputs:
        assert re.fullmatch(r'M[0-9]{3}',key) and key not in out
        assert re.fullmatch(r'(?:scale/xmp/cache/targetc/[0-9]+_[0-9]+|pairs/study/expertC/a[0-9]{4}|scale/s24/cache/(?:train|test|val)/srgb_images_style_0/img_[0-9]+)\.npy',p)
        file=(root/p).resolve()
        assert file.is_relative_to(root)
        if not file.is_file():
            out[key]=None
        else:
            grid,pixels,_=stats(file)
            out[key]=[grid,pixels]
    print(json.dumps(out))

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
