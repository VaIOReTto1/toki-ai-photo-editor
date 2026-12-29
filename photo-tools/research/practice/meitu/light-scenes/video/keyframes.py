"""Read presentation-order keyframe positions in the previously verified silent clips."""
import argparse
import json
from pathlib import Path
import subprocess
from measure_texture import HERE, read, verify_video


def indices(path, panel):
    verify_video(path, panel)
    raw = subprocess.check_output([
        'ffprobe', '-v', 'error', '-threads', '2', '-protocol_whitelist', 'file,pipe',
        '-show_entries', 'frame=key_frame,pict_type,pkt_size', '-of', 'json', str(path)
    ], stdin=subprocess.DEVNULL)
    frames = json.loads(raw)['frames']
    if len(frames) != panel['frameCount']:
        raise ValueError('Different number of frames')
    flagged = {str(n): int(r['pkt_size']) for n, r in enumerate(frames) if r['key_frame']}
    assert all(frames[int(n)]['pict_type'] == 'I' for n in flagged)
    return flagged


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directories', type=Path, nargs='+')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    out = {}
    for key, panel in read('panels').items():
        name = panel['url'].split('feed_id=')[-1]+'.mp4'
        path = next((d/name for d in args.directories if (d/name).is_file()), None)
        if path is None:
            raise FileNotFoundError(name)
        out[key] = indices(path, panel)
    if args.check:
        if out != json.loads((HERE/'keyframes.json').read_text(encoding='utf-8')):
            raise ValueError('Keyframe positions or packet sizes changed')
        print('Keyframes match.')
    else:
        print(json.dumps(out, separators=(',', ':')))


if __name__ == '__main__':
    main()
