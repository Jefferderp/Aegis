"""Catch reintroduced upstream UI gates before automatically releasing a merge."""
from pathlib import Path
import xml.etree.ElementTree as ET

main = Path('app/src/main')
auth = (main / 'java/com/beemdevelopment/aegis/ui/AuthActivity.java').read_text()
assert 'PasswordReminder' not in auth and 'password_reminder' not in auth, 'reminder still affects unlock'
resume = auth.split('public void onResume()', 1)[1].split('\n    }', 1)[0]
assert '_bioPrompt = showBiometricPrompt();' in resume, 'missing automatic prompt'
assert 'setNegativeButtonText(getString(R.string.password))' in auth, 'missing password fallback'
assert 'prompt.authenticate(info, cryptoObj)' in auth, 'expected Android Keystore authentication'
for element in ET.parse(main / 'res/xml/preferences_security.xml').iter():
    assert not any('password_reminder' in v for v in element.attrib.values())
assert 'auth_use_biometrics' not in (main / 'res/layout/activity_auth.xml').read_text()
