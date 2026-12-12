"""Exercise the shared state and scheduler without a Show or network."""
import asyncio
from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'relay'), str(ROOT/'host/show-panel')]
import server
with patch.dict(sys.modules, {'aioesphomeapi': Mock(), 'mix': Mock()}):
    import image_cycle as cycle


class Switch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = Path(tmp.name)/'images.state'
        self.addCleanup(patch.stopall)
        patch.object(server, 'IMAGES', state).start()
        patch.object(cycle, 'STATE', state).start()
        patch.object(cycle, 'DEVICE_HOLD', Path(tmp.name)/'hold').start()

    def test_commands(self):
        self.assertTrue(cycle.images_on())
        for q, want in [('Schalte die Bilder aus.', False), ('Sind die Bilder an?', False),
                        ('Bilder bitte einschalten', True), ('Bitte die Bilder ausschalten', False),
                        ('Bilder?', False), ('Bilder an!', True), ('Ist die Bildanzeige aus?', True)]:
            self.assertEqual(server.local_images(q)[1]['images'], want)
            self.assertEqual(cycle.images_on(), want)
        for q in ['Bildschirm aus', 'Licht an', 'Erinnere mich in 5 Minuten an Bilder', 'Bilder nicht ausschalten']:
            self.assertEqual(server.local_images(q), (None, None))

    def test_off_waits(self):
        server.local_images('Bilder aus')
        with patch.object(cycle, 'datetime') as clock, patch.object(cycle.threading, 'Thread'), \
             patch.object(cycle, 'pick_card') as pick, patch.object(cycle.asyncio, 'sleep') as sleep:
            clock.now.return_value = datetime(2026, 12, 12, 22, 35, 51)
            sleep.side_effect = asyncio.CancelledError
            with self.assertRaises(asyncio.CancelledError):
                asyncio.run(cycle.main())
            sleep.assert_awaited_once_with(249.0)
            pick.assert_not_called()


if __name__ == '__main__':
    unittest.main()
