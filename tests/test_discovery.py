from datetime import date, timedelta
import unittest
from unittest.mock import patch

from gcfi.discovery import Event, evaluate, split_events
from gcfi.video_scene import signed_rows
from gcfi.video_story import archive


class DiscoveryTest(unittest.TestCase):
    def test_training_labels_must_end_before_test_signal(self):
        days = [(date(2024, 1, 1)+timedelta(days=i)).isoformat() for i in range(200)]
        events = [Event(days[i], days[i+2], days[i+7], 2., -.05, .04) for i in range(1, 192)]
        train, test = split_events(events)
        self.assertLess(max(row.exit for row in train), min(row.signal for row in test))
        self.assertGreater(len(events), len(train)+len(test))

    def test_weak_rule_is_dismissed_and_holm_family_keeps_missing_hypotheses(self):
        days = [date(2020, 1, 1)+timedelta(days=i*10) for i in range(100)]
        events = [Event(day.isoformat(), (day+timedelta(days=2)).isoformat(), (day+timedelta(days=7)).isoformat(),
                        2., -.06, .05 if i < 55 else -.04)
                  for i, day in enumerate(days)]
        with patch('gcfi.discovery.opportunities', return_value=events):
            study = evaluate({'SPY':{}}, {'SPY':{'source':'https://etfiq.com/funds/spy'}})
        row = next(item for item in study['candidates'] if item['ticker']=='SPY' and item['family']=='rebound')
        self.assertEqual(len(study['candidates']), 60)
        self.assertEqual(row['status'], '棄却')
        self.assertEqual(row['evaluation']['win_rate'], 0.)
        self.assertEqual(study['accepted'], 0)

    def test_video_sides_use_signed_real_editions_without_inventing_routes(self):
        sessions = [{'date':'2026-11-01','funds':{'X':[None,None,'missing']}},
                    {'date':'2026-11-02','funds':{'X':[300,None,'ok'],'Y':[-400,None,'ok']}}]
        frames = archive(sessions, {'X':{},'Y':{}})
        self.assertEqual(len(frames),1)
        chapter = type('Mode', (), {'mode':'replay'})()
        self.assertEqual(signed_rows(frames[0], chapter, {}), [[['X',300]],[['Y',-400]]])


if __name__ == '__main__':
    unittest.main()
