#!/usr/bin/env python3
"""Offline scene-contract checks. No devices, network or third-party packages."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
# Import only; actual API access must never occur in these tests.
with patch.dict(sys.modules, {'aioesphomeapi': types.ModuleType('aioesphomeapi')}):
    spec = importlib.util.spec_from_file_location('device_show', ROOT/'host/show-panel/device_show.py')
    panel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(panel)


def blocks(node):
    yield node
    for child in node.get('children', []):
        yield from blocks(child)


class SceneExamples(unittest.TestCase):
    def setUp(self):
        self.read = patch.object(panel, 'get_plain', return_value=20.0)
        self.common = patch.object(panel, 'get_common', return_value={'min': 5, 'max': 60})
        self.read.start()
        self.common.start()
        self.addCleanup(self.read.stop)
        self.addCleanup(self.common.stop)

    def scene(self, caps, **result):
        panel.devices = [{'name': 'Testgerät', 'room': 'Testraum', 'caps': caps,
                          'capTargets': {cap: 'test.'+cap for cap in caps}}]
        return list(blocks(panel.scene_for({'device': 'Testgerät', **result})['scene']))

    def test_switch(self):
        scene = self.scene(['onoff'], value=False)
        self.assertTrue(any(x.get('type') == 'toggle' and not x['on'] for x in scene))

    def test_light_presets_and_numeric_fallback(self):
        scene = self.scene(['onoff', 'brightness', 'color'], brightness=True)
        dim = next(x for x in scene if x.get('id') == 'dim')
        self.assertIsNot(type(dim['value']), bool)
        self.assertEqual([x['label'] for x in scene if x.get('type') == 'chip'],
                         ['Warm', 'Neutral', 'Kalt', 'Rot', 'Gelb', 'Blau'])

    def test_thermostat_range(self):
        scene = self.scene(['onoff', 'setpoint', 'temperature'], setpoint=100)
        item = next(x for x in scene if x.get('id') == 'setpoint')
        self.assertEqual((item['min'], item['max'], item['value']), (5, 60, 60))

    def test_sensor_read_only_scene(self):
        scene = self.scene(['temperature'])
        self.assertFalse(any(x.get('type') in ('toggle', 'stepper') for x in scene))
        self.assertFalse(any(x.get('id') == 'device_toggle' for x in scene))

    def test_no_room_invented(self):
        self.scene(['onoff'])
        panel.devices[0]['room'] = None
        scene = list(blocks(panel.scene_for({'device': 'Testgerät'})['scene']))
        self.assertTrue(any('Raum unbekannt' in x.get('text', '') for x in scene))


class NativeLight(unittest.TestCase):
    def setUp(self):
        with patch.dict(sys.modules, {'aioesphomeapi': types.ModuleType('aioesphomeapi')}):
            spec = importlib.util.spec_from_file_location('tess_light', ROOT/'host/show-panel/tess_light.py')
            self.light = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.light)
        self.light.NAME = 'Test'
        self.light.TARGETS = dict(onoff='a', brightness='b', color='c')

    def test_exact_mapping(self):
        result = dict(device='Test', datapoint='a', ok=True)
        devices = [dict(name='Test', capTargets=dict(self.light.TARGETS))]
        self.assertTrue(self.light.matches(result, devices))
        self.assertFalse(self.light.matches(result, devices * 2))
        self.assertFalse(self.light.matches(dict(result, dry_run=True), devices))
        devices[0]['capTargets']['color'] = 'other'
        self.assertFalse(self.light.matches(result, devices))

    def test_touch(self):
        e = types.SimpleNamespace(data={'entity_id': self.light.ENTITY}, is_event=False,
                                  service='light.toggle', data_template={})
        self.assertEqual(self.light.decode(e), ('toggle', None))
        e.service = 'light.turn_on'
        for field, value, expected in [('brightness_pct', '75', ('brightness', 75)),
                                       ('hs_color', '[120, 100]', ('color', '#00FF00')),
                                       ('color_temp_kelvin', '6500', ('color', '#FFFFFF')),
                                       ('brightness_pct', '101', None)]:
            e.data_template = {field: '{{ ' + value + ' }}'}
            self.assertEqual(self.light.decode(e), expected)
        e.service = 'light.toggle'
        e.data['entity_id'] = 'other'
        self.assertIsNone(self.light.decode(e))

    def test_switch_and_readback(self):
        with patch.object(self.light, 'io', side_effect=[True, None, False]) as io, patch.object(self.light.time, 'sleep'):
            self.light.change(('toggle', None))
            self.assertEqual([x.args for x in io.call_args_list], [('onoff',), ('onoff', False), ('onoff',)])


if __name__ == '__main__':
    unittest.main()
