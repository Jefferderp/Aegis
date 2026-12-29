"""Select published Aegis releases by numeric version, not GitHub's Latest badge."""
import json
import re
import subprocess
import sys

API = 'repos/beemdevelopment/Aegis/releases'
FIELDS = '{tag_name, name, draft, prerelease, published_at, assets: [.assets[].name]}'
TAG = re.compile(r'v[0-9]+\.[0-9]+(?:\.[0-9]+)?')
PREVIEW = re.compile(
    r'alpha|beta|preview|pre[-_. ]*release|nightly|snapshot|canary|experimental|'
    r'release[-_. ]*candidate|(?<![a-z])(?:rc|dev|pre|testing|test|milestone)(?![a-z])', re.I)


def version(tag):
    parts = tag[1:].split('.')
    return tuple(map(int, parts)) + (0,) * (3 - len(parts))


def stable(release):
    return (bool(release.get('published_at'))
            and release.get('draft') is False and release.get('prerelease') is False
            and TAG.fullmatch(release['tag_name']) is not None
            and not PREVIEW.search(release.get('name') or '')
            and not any(PREVIEW.search(a) for a in release['assets'] if a.lower().endswith('.apk')))


def select(releases, current):
    # Never roll back the fork, including when upstream withdraws a release.
    floor = version(current)
    eligible = (r for r in releases if stable(r) and
                (r['tag_name'] == current or version(r['tag_name']) > floor))
    return max(eligible, key=lambda r: version(r['tag_name']), default=None)


def apk_name(release):
    apks = [a for a in release['assets'] if a.endswith('.apk')]
    if len(apks) != 1 or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]*\.apk', apks[0]):
        raise ValueError('Expected one upstream APK with a safe filename')
    return apks[0]


def main(tag, expected_apk=None):
    if not TAG.fullmatch(tag):
        raise ValueError('Invalid Aegis version')
    if expected_apk is not None:
        # Upstream may have reclassified the release while the APK was building.
        release = json.loads(subprocess.check_output(['gh', 'api', f'{API}/tags/{tag}', '--jq', FIELDS]))
        if not stable(release) or release['tag_name'] != tag or apk_name(release) != expected_apk:
            raise ValueError('Upstream stable release changed before publication')
        return

    rows = subprocess.check_output(['gh', 'api', '--paginate', f'{API}?per_page=100',
                                    '--jq', '.[] | ' + FIELDS], text=True)
    release = select(map(json.loads, rows.splitlines()), tag)
    if release:
        print(release['tag_name'], apk_name(release))


if __name__ == '__main__':
    main(*sys.argv[1:])
