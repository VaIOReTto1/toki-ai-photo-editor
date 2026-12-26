"""Local desk checks. No real job, site request or photo is used."""
from pathlib import Path
from unittest.mock import patch
import json, os, tempfile, unittest
import publisher, work
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

class Publishing(unittest.TestCase):
    def test_thread_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            # Test only an ephemeral key for a fictitious context.
            import base64
            p=Path(directory)/'test.key'
            v=Path(directory)/'pub.json'
            key=ec.generate_private_key(ec.SECP256R1())
            p.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(b'fixture')))
            p.chmod(0o600)
            v.write_text(json.dumps({'verify':base64.b64encode(key.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)).decode()}))
            with patch.object(publisher,'KEY_FILE',p),patch.object(publisher,'PUBLIC',v),patch.dict(os.environ,{'CODEX_THREAD_ID':'fixture'}):
                self.assertEqual(len(publisher.authorize(publisher.signing_key(),'claim',{},b'1')['X-Desk-Signature']),128)
                os.environ['CODEX_THREAD_ID']='different'
                with self.assertRaises(SystemExit):publisher.signing_key()
                del os.environ['CODEX_THREAD_ID']
                with self.assertRaises(SystemExit):publisher.signing_key()
    def test_read_is_never_publication(self):
        from contextlib import redirect_stdout
        import io
        with tempfile.TemporaryDirectory() as d,patch.object(work.review_photo,'ROOT',Path(d)),patch.object(publisher,'signing_key'),patch.object(work.getpass,'getpass',return_value=json.dumps(dict(ref='1'*64,owner='2'*64))):
            for action in ('get','vision','review'):
                response=dict(photo=dict(id='0'*32,group='2026-12-24.01',expires=9000000000,number=1),revision=1,delivered='a'*64)
                with patch.object(work.sys,'argv',['work.py',action]),patch.object(work,'call',return_value=response) as call,redirect_stdout(io.StringIO()):
                    work.main()
                    call.assert_called_once_with('claim')

if __name__=='__main__':unittest.main()
