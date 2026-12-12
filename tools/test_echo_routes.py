"""Offline regression tests for voice fallback and native measurement views."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'host/show-panel'), str(ROOT/'relay')]
with patch.dict(sys.modules, {'aioesphomeapi': SimpleNamespace()}):
    import tess_devices as panel
import server


class Routes(unittest.TestCase):
    def test_retry(self):
        messages = [{'role': 'user', 'content': 'Messfrage'}]
        for result in (None, {'ok': True}, {'failed': ['a']}, {'datapoint': 'x'},
                       {'reason': 'fehler:TimeoutError'}):
            self.assertIsNone(server.route_home(messages, result, 'room'))
        routed = server.route_home(messages, {'ok': False, 'reason': 'frage'}, 'test room')
        self.assertIn('test%20room', routed[0]['content'])
        self.assertEqual(routed[-1], messages[0])

    def setUp(self):
        self.rows = [dict(name='Test', capTargets={'temperature':'t', 'setpoint':'s', 'onoff':'o'})]
        self.query = dict(ok=True, device='Test', datapoint='t', value=19, query=True)
        self.config = patch.object(panel, 'CONFIG').start()
        self.addCleanup(patch.stopall)
        self.config.read_text.return_value = '{"catalog":true}'
        data = {'t':dict(val=19, common=dict(unit='°C')),
                's':dict(val=21, common=dict(write=True, unit='°C', min=5, max=30, step=0.5)),
                'o':dict(val=0, common=dict(type='boolean', write=True))}
        patch.object(panel, 'io', side_effect=lambda key: data[key]).start()

    def test_thermostat_query(self):
        view = panel.select(self.query, self.rows)
        tiles = view.tiles()
        self.assertEqual([x['entity'].split('.')[0] for x in tiles], ['switch','climate','sensor'])
        for n in (4, 5, 21.5, 21.7, 30, 31):
            event = SimpleNamespace(service='climate.set_temperature', is_event=False,
                data={'entity_id':tiles[1]['entity']}, data_template={'temperature':'{{ '+str(n)+' }}'})
            self.assertEqual(bool(view.decode(event)), n in (5,21.5,30))
            event.data['entity_id'] = tiles[2]['entity']
            self.assertIsNone(view.decode(event))

    def test_sensor_scope(self):
        self.config.read_text.return_value = '{"devices":{"Test":{"temperature":"t"}}}'
        view = panel.select(self.query, self.rows)
        self.assertEqual(len(view.tiles()), 1)
        self.assertFalse(view.routes)
        for change in (dict(stale=True), dict(dry_run=True), dict(value=None), dict(ok=False)):
            self.assertIsNone(panel.select({**self.query, **change}, self.rows))
        self.assertIsNone(panel.select(self.query, self.rows*2))


if __name__ == '__main__':
    unittest.main()
