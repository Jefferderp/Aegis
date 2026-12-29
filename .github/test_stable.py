"""Offline release policy checks: python3 -B .github/test_stable.py"""
import json
import unittest
from unittest.mock import patch

import stable


def release(tag='v3.5', **overrides):
    return dict({'tag_name': tag, 'name': tag, 'draft': False, 'prerelease': False,
                 'published_at': '2026-12-01T00:00:00Z', 'assets': [f'aegis-{tag}.apk']},
                **overrides)


class StableTest(unittest.TestCase):
    def test_mixed_feed_uses_highest_numeric_stable(self):
        rows = [release('v4.0-beta1'), release('v4.0', prerelease=True),
                release('v3.9.9'), release('v3.10.1'), release('v3.10')]
        self.assertEqual(stable.select(rows, 'v3.4.3'), release('v3.10.1'))

    def test_preview_only_feed_has_no_candidate(self):
        for row in [release(draft=True), release(prerelease=True), release(published_at=None),
                    release('v3.5-alpha1'), release('v3.5b2'), release('v3.5-rc.1'),
                    release(name='Aegis 3.5 BETA 1'), release(name='v3.5 Alpha'),
                    release(name='Aegis Release-Candidate 2'), release(name='v3.5 RC1'),
                    release(name='Nightly'), release(name='Preview'),
                    release(assets=['aegis-v3.5-beta1.apk'])]:
            with self.subTest(row=row):
                self.assertIsNone(stable.select([row], 'v3.4.3'))

    def test_current_is_eligible_but_no_rollback(self):
        self.assertIsNone(stable.select([release('v3.4.2')], 'v3.4.3'))
        self.assertEqual(stable.select([release(), release('v3.6-alpha')], 'v3.5'), release())

    @patch('stable.subprocess.check_output')
    def test_recheck_before_publish(self, api):
        api.return_value = json.dumps(release())
        stable.main('v3.5', 'aegis-v3.5.apk')
        for row in [release(prerelease=True), release(name='Beta'), release('v3.6'),
                    release(assets=['renamed.apk'])]:
            api.return_value = json.dumps(row)
            with self.assertRaises(ValueError):
                stable.main('v3.5', 'aegis-v3.5.apk')


if __name__ == '__main__':
    unittest.main()
