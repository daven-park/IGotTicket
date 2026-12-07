import json
from pathlib import Path
import unittest

from render import bundle

ROOT = Path(__file__).resolve().parents[2] / 'infra/gcp-placement'


class Schedule(unittest.TestCase):
    def test_TIME_01_test_operating_hours(self):
        config = json.loads((ROOT / 'test/main.tf.json').read_text())
        self.assertEqual(config['variable']['test_schedule']['default'],
                         {'start_hour': 9, 'stop_hour': 18, 'weekdays_only': True})
        self.assertEqual(config['module']['placement']['test_schedule'], '${var.test_schedule}')

    def test_TIME_02_production_has_no_schedule_input(self):
        config = json.loads((ROOT / 'production/main.tf.json').read_text())
        self.assertNotIn('test_schedule', config['variable'])
        self.assertNotIn('test_schedule', config['module']['placement'])

    def test_TIME_03_containers_restart_with_docker(self):
        services = bundle('refs/heads/develop', 'core', False)['compose']['services']
        self.assertEqual(len(services), 7)
        for name, service in services.items():
            with self.subTest(service=name):
                self.assertEqual(service['restart'], 'unless-stopped')


if __name__ == '__main__':
    unittest.main()
