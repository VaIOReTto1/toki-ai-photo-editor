"""Authorize this room's work requests only from the enrolled conversation."""
import base64, hashlib, json, os, time
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

KEY_FILE = Path(os.environ.get('TOKI_SIGNING_KEY') or Path.home() / '.config' / 'toki-ai-photo-editor' / 'signing.pem')
PUBLIC = Path(__file__).resolve().parents[1] / 'worker' / 'publisher.json'

def signing_key():
    # The thread binding prevents accidental use by a different job sharing
    # this workspace. The random private key, not a thread ID, grants access.
    context = os.environ.get('CODEX_THREAD_ID')
    if not context or not PUBLIC.is_file() or not KEY_FILE.is_file() or KEY_FILE.stat().st_mode & 0o077:
        raise SystemExit('未找到当前主对话的独立发布权限，已停止。')
    try:
        key = serialization.load_pem_private_key(KEY_FILE.read_bytes(), context.encode())
    except (TypeError, ValueError):
        raise SystemExit('本对话没有发布权限。') from None
    public = key.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
    if base64.b64encode(public).decode() != json.loads(PUBLIC.read_text())['verify']:
        raise SystemExit('站点发布配置与本对话不符。')
    return key

def authorize(key, op, headers, body):
    stamp = str(int(time.time()))
    fields = ['film-room-work-v1', op, stamp]
    fields.extend(headers.get('X-Work-'+name,'') for name in ('Ref','Owner','Offset','Part','Sha'))
    fields.append(hashlib.sha256(body).hexdigest())
    msg = '\n'.join(fields).encode('ascii')
    sig = key.sign(msg, ec.ECDSA(hashes.SHA256()))
    r,s = decode_dss_signature(sig)
    return {'X-Desk-Time':stamp, 'X-Desk-Signature':(r.to_bytes(32,'big')+s.to_bytes(32,'big')).hex()}
