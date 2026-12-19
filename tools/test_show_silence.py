import runpy
from pathlib import Path
import unittest

relay = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'relay/server.py'))


class Silence(unittest.TestCase):
    def test_scope(self):
        cfg = {'device_tokens': {'show': 'a', 'dot': 'b'}}
        self.assertFalse(relay['silence_enabled'](cfg, 'show'))
        cfg['silent_show_ids'] = ['show', 'other']
        for name in ('show', 'dot', 'other'):
            self.assertEqual(relay['silence_enabled'](cfg, name), name == 'show')

    def test_reply(self):
        for content, extra, expected in [('Still.', {}, True), ('Ich bin still!', {}, True),
                ('Still. Weiter?', {}, False), ('Still.', {'tool_calls': []}, False),
                ('Still.', {'function_call': {'name': 'demo'}}, False)]:
            msg = dict(role='assistant', content=content, **extra)
            self.assertEqual(relay['silence_reply']({'choices': [{'message': msg}]}), expected)
            self.assertEqual(msg['content'], '' if expected else content)
        for value in (None, {}, {'choices': [1, 2]}):
            self.assertFalse(relay['silence_reply'](value))


if __name__ == '__main__':
    unittest.main()
