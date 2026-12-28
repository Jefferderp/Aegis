"""Offline regression checks: python3 -B .github/test_audit.py"""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import audit


class AuditTest(unittest.TestCase):
    def test_first_run_repeat_and_utc_boundary(self):
        day = 86400
        last = 20000 * day + day - 1
        self.assertTrue(audit.due('', last))
        self.assertFalse(audit.due(str(last), last))
        self.assertFalse(audit.due(str(last), last + 29 * day))
        self.assertTrue(audit.due(str(last), last + 29 * day + 1))
        self.assertTrue(audit.due(str(last), last + 31 * day))

    def test_checksums(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            apk = folder / 'aegis.apk'
            sums = folder / 'SHA256SUMS'
            apk.write_bytes(b'fixture')
            digest = sha256(apk.read_bytes()).hexdigest()
            sums.write_text(f'{digest}  {apk.name}\n')
            assets = {p.name: 'sha256:' + sha256(p.read_bytes()).hexdigest() for p in (apk, sums)}
            self.assertEqual(audit.verify_files(folder, apk.name, assets), digest)
            apk.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'asset digest'):
                audit.verify_files(folder, apk.name, assets)
            assets[apk.name] = 'sha256:' + sha256(apk.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, 'published SHA256SUMS'):
                audit.verify_files(folder, apk.name, assets)

    @patch.dict('os.environ', ANDROID_HOME='/fixture')
    @patch.object(audit, 'run')
    def test_signer_and_manifest(self, run):
        scheme = 'Verified using v2 scheme (APK Signature Scheme v2): true\n'
        cert = f'Signer #1 certificate SHA-256 digest: {audit.CERT}'
        manifest = f"package: name='{audit.PACKAGE}' versionName='3.4.3'\napplication-label:'Aegis'"
        for line in (cert, cert.replace('Signer #1', 'V3.0 Signer:')):
            run.side_effect = [scheme + line, manifest]
            audit.verify_android('fixture.apk', '3.4.3')
        for bad in (cert, scheme + cert.replace(audit.CERT, 'f' * 64),
                    scheme + cert + '\nSigner #2 certificate SHA-256 digest: unexpected'):
            run.side_effect = [bad]
            with self.assertRaisesRegex(ValueError, 'certificate'):
                audit.verify_android('fixture.apk', '3.4.3')
        for bad in (manifest.replace(audit.PACKAGE, 'moe.derp.aegis'),
                    manifest.replace('3.4.3', '3.4.2'), manifest.replace('Aegis', 'Other')):
            run.side_effect = [scheme + cert, bad]
            with self.assertRaisesRegex(ValueError, 'Package'):
                audit.verify_android('fixture.apk', '3.4.3')


if __name__ == '__main__':
    unittest.main()
