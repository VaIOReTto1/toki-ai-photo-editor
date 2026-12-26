import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

import offline
import review_photo as r

HERE=Path(__file__).resolve().parent


class Offline(unittest.TestCase):
    def test_separate_local_copies_and_external_journal(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(r,'ROOT',root/'private'))
        self.enterContext(patch.dict(os.environ, {'TOKI_ROLLS':str(r.ROOT)}))
        path=root/'example.jpg'
        original=subprocess.check_output(['node','fixture.cjs','original'],cwd=HERE)
        path.write_bytes(original)
        d=offline.start(path)
        self.assertNotEqual(d,offline.start(path))
        self.assertEqual((d/'original').read_bytes(),original)
        meta=r.read(d,'info.json')
        self.assertTrue(meta['offline'])
        self.assertNotIn('owner',meta)
        self.assertLessEqual(meta['expires']-time.time(),21600)
        self.assertTrue((d/'photo-plan.json').is_file())
        self.assertEqual(path.read_bytes(),original)
        with self.assertRaisesRegex(ValueError,'构思'):
            offline.external(d,'proof.png')
        (d/'release.jpg').write_bytes(subprocess.check_output(['node','fixture.cjs','result'],cwd=HERE))
        with patch.object(r,'run',return_value='exists'):
            f=offline.external(d,'release.jpg')
            self.assertEqual(r.read(d,f.name)['result'],r.digest(d/'release.jpg'))
            with self.assertRaises(FileExistsError):offline.external(d,'release.jpg')
            with self.assertRaises(ValueError):offline.external(d,'../release.jpg')

    def test_invalid_input_is_not_copied(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(r,'ROOT',root/'private'))
        p=root/'not-a-picture.jpg'
        p.write_bytes(b'bad file')
        with self.assertRaises((ValueError,OSError)):offline.start(p)
        self.assertFalse(r.ROOT.exists())

if __name__=='__main__':
    unittest.main()
