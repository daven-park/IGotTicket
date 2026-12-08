"""CD-10: one missed GitHub schedule must not leave a release waiting all workday."""
from datetime import datetime, timezone
from pathlib import Path
import re
import unittest
from cicd import in_window


class ScheduleRecovery(unittest.TestCase):
    def slots(self):
        workflow = Path(__file__).resolve().parents[2] / '.github/workflows/gke-deploy.yml'
        expressions = re.findall(r"^\s+- cron: '([^']+)'$", workflow.read_text(encoding='utf-8'), re.M)
        slots = set()
        for expression in expressions:
            minute, hours, day, month, weekday = expression.split()
            self.assertEqual((day, month, weekday), ('*', '*', '1-5'))
            for hour in hours.split(','): slots.add((int(hour), int(minute)))
        return sorted(slots)

    def test_CD_10_missing_first_event_still_leaves_five_same_day_retries(self):
        slots = self.slots()
        self.assertEqual(slots, [(0, 17), (0, 47), (1, 17), (3, 17), (6, 17), (8, 17)])
        self.assertEqual(len(slots[1:]), 5)

    def test_CD_10_every_retry_is_within_the_approved_rollout_window(self):
        for hour, minute in self.slots():
            self.assertTrue(in_window(datetime(2026, 12, 8, hour, minute, tzinfo=timezone.utc)))


if __name__ == '__main__': unittest.main()
