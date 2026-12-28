"""Read-only check of the published fork APK. Only emit a report after all checks."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

CERT = '208ff00824d10e3fc89217bd3b6d2005b6224edfeba31ceac19102a36e3f111d'
PACKAGE = 'com.beemdevelopment.aegis'


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def due(last, now):
    # UTC calendar days: an earlier scheduler start on day 30 is still due.
    return not last or now // 86400 - int(last) // 86400 >= 30


def verify_files(directory, apk, assets):
    digests = {}
    for name in (apk, 'SHA256SUMS'):
        with (directory / name).open('rb') as f:
            digest = sha256(f.read()).hexdigest()
        if assets[name] != 'sha256:' + digest:
            raise ValueError(f'GitHub asset digest mismatch: {name}')
        digests[name] = digest
    # Do not treat downloaded text as a list of paths to read.
    if (directory / 'SHA256SUMS').read_bytes() != f'{digests[apk]}  {apk}\n'.encode():
        raise ValueError('APK does not match published SHA256SUMS')
    return digests[apk]


def verify_android(path, version):
    tools = Path(os.environ['ANDROID_HOME']) / 'build-tools/36.0.0'
    signature = run(tools / 'apksigner', 'verify', '--verbose', '--print-certs', path)
    signers = re.findall(r'^(?:Signer #\d+|V[\d.]+ Signer):? certificate SHA-256 digest: (\S+)$',
                         signature, re.MULTILINE)
    if set(signers) != {CERT} or 'Verified using v2 scheme (APK Signature Scheme v2): true' not in signature.splitlines():
        raise ValueError('Unexpected signing certificate or missing APK Signature Scheme v2')
    manifest = run(tools / 'aapt2', 'dump', 'badging', path).splitlines()
    if not any(line.startswith(f"package: name='{PACKAGE}' ") and f" versionName='{version}'" in line
               for line in manifest) or "application-label:'Aegis'" not in manifest:
        raise ValueError('Package, version or label mismatch')


def main():
    last = run('git', 'log', '-1', '--format=%ct', '--', '.github/release-audit.md')
    if not due(last, int(time.time())):
        print('Published APK audit not due yet.')
        return

    repo, tag, apk = (os.environ[k] for k in ('GITHUB_REPOSITORY', 'RELEASE', 'APK'))
    release = json.loads(run('gh', 'api', f'repos/{repo}/releases/latest'))
    if release['tag_name'] != tag or release['draft'] or release['prerelease']:
        raise ValueError('Stable release changed during verification')
    assets = {a['name']: a['digest'] for a in release['assets'] if a['state'] == 'uploaded'}
    if [name for name in assets if name.endswith('.apk')] != [apk] or 'SHA256SUMS' not in assets:
        raise ValueError('Expected the upstream APK filename and SHA256SUMS')

    sha = run('git', 'rev-parse', f'refs/tags/{tag}^{{commit}}')
    version = tag.split('-fork.')[0].removeprefix('v')
    run('python3', '-I', '.github/check-unlock.py')
    with tempfile.TemporaryDirectory(dir=os.environ['RUNNER_TEMP']) as tmp:
        run('gh', 'release', 'download', tag, '-R', repo, '-D', tmp, '-p', apk, '-p', 'SHA256SUMS')
        digest = verify_files(Path(tmp), apk, assets)
        verify_android(Path(tmp) / apk, version)

    url = f"{os.environ['GITHUB_SERVER_URL']}/{repo}"
    today = datetime.now(timezone.utc).date()
    report = f"""# Aegis release integrity audit

[Passed on {today} UTC]({url}/actions/runs/{os.environ['GITHUB_RUN_ID']}) · [{tag}]({url}/releases/tag/{tag}) · [Release source `{sha}`]({url}/commit/{sha})

- `{apk}` matches the upstream filename and published `SHA256SUMS`.
- Both GitHub asset digests match. APK SHA-256: `{digest}`.
- APK Signature Scheme v2 verified. Pinned signing certificate SHA-256: `{CERT}`.
- Manifest verified: Aegis `{version}`, package `{PACKAGE}`.
- Fork source checks passed for automatic biometric prompt, password fallback and no periodic reminders."""
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        print('report<<END_REPORT', report, 'END_REPORT', sep='\n', file=output)
    print(report)


if __name__ == '__main__':
    main()
