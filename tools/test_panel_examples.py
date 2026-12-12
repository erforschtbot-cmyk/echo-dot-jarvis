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


if __name__ == '__main__':
    unittest.main()
