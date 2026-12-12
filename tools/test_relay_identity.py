"""Offline identity tests: no gateway or device access."""
from pathlib import Path
import runpy
import secrets
import unittest

identify = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'relay/server.py'))['identify_device']


class Identity(unittest.TestCase):
    def test_tokens(self):
        a, b = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        cfg = {'device_tokens': {'dot': a, 'show': b}}
        for name, token in cfg['device_tokens'].items():
            self.assertEqual(identify(cfg, 'Bearer ' + token), name)
        for header in ('', 'Bearer invalid', 'Bearer ö', 'Bearer ' + secrets.token_urlsafe(32)):
            self.assertIsNone(identify(cfg, header))
        self.assertIsNone(identify({'device_token': a}, 'Bearer ' + a))
        cfg['device_tokens']['show'] = a
        self.assertIsNone(identify(cfg, 'Bearer ' + a))


if __name__ == '__main__':
    unittest.main()
