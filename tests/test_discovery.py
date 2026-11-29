from datetime import date, timedelta
import unittest
from unittest.mock import patch

import numpy as np

from gcfi.discovery import Event, evaluate, peer_signs, split_events
from gcfi.flow_history import distinct_filings
from gcfi.narration import clean, reading
from gcfi.video import caption_lines, chapter_spans, verify_audio
from gcfi.video_evidence import amount_ja, analogues, episode
from gcfi.video_story import chapters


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
        self.assertEqual(len(study['candidates']), 120)
        self.assertEqual(row['status'], '棄却')
        self.assertEqual(row['evaluation']['win_rate'], 0.)
        self.assertEqual(study['accepted'], 0)

    def test_video_subject_omits_unrelated_company_and_does_not_infer_receiving_fund(self):
        day = '2026-11-02'
        brief = {'as_of':day,'context':[],'source_edition':'https://etfiq.com/data/flows/daily/latest.json'}
        etfs = {'sessions':[{'date':day,'funds':{'IHI':[-229758420,-5.78,'ok'],'XHE':[10,.2,'ok']}}],
                'labels':{'IHI':{'name':'Medical-device ETF'}},'profiles':{}}
        exposure = {'rows':[
            {'name':'Unrelated','contributions':[{'ticker':'XLV','weight_pct':20.,'estimated':10000000}]},
            {'name':'ABBOTT LABORATORIES','contributions':[{'ticker':'IHI','weight_pct':15.,'estimated':-450000}]},
        ]}
        story = episode(brief, etfs, exposure, 'IHI', {}, {})
        self.assertEqual(story['counterparty'],'unverified')
        self.assertEqual(story['peer']['fund'],'XHE')
        self.assertEqual([(company['fund'],company['symbol']) for company in story['companies']],[('IHI','ABT')])
        for detailed in (True,False):
            scenes=chapters(story,detailed=detailed)
            self.assertEqual(tuple(row.key for row in scenes),
                             ('finding','flow','baseline','companies','history','watch'))
            self.assertIn('相手先は確認できません',scenes[1].beats[0].caption)
            self.assertNotIn('Unrelated',''.join(beat.caption for scene in scenes for beat in scene.beats))

    def test_historical_scene_uses_only_same_sign_complete_cases_before_edition(self):
        days = [(date(2024,1,1)+timedelta(days=i)).isoformat() for i in range(50)]
        flow = {day:i%2 for i,day in enumerate(days)}
        tri = {day:100+i for i,day in enumerate(days)}
        flow[days[25]] = -20
        flow[days[40]] = -100
        cases = analogues('IHI',flow,tri,days[41],-1)
        self.assertEqual([x['date'] for x in cases],[days[25]])
        self.assertEqual(cases[0]['end'],days[30])
        self.assertAlmostEqual(cases[0]['prices'][-1][1],4)

    def test_yen_and_dollar_labels_use_japanese_units_without_splitting_amount(self):
        label=amount_ja(229758420,rounded=True)
        self.assertEqual(label,'2億3,000万米ドル')
        self.assertEqual(amount_ja(36476447959,'円',rounded=True),'364億7,600万円')
        lines=caption_lines(f'医療機器ETFから推定で約{label}が流出しました。')
        self.assertTrue(any(label in line for line in lines))

    def test_documentary_timing_gives_the_single_sentence_opening_a_shorter_slot(self):
        speeches=[[7.],[6.,6.,5.],[7.,8.],[9.,10.,10.],[8.,7.,8.],[5.,8.]]
        spans, pause=chapter_spans(speeches,180)
        self.assertAlmostEqual(sum(spans),180.)
        self.assertLess(spans[0],14)
        self.assertGreater(spans[3],38)
        self.assertLessEqual(pause,6.)
        self.assertEqual(chapter_spans(speeches,40),([40/6]*6,.28))

    def test_same_day_peers_discard_stale_scope_and_multiday_rows(self):
        editions = [{'date':'2026-11-02', 'funds':{'SOXX':[12,None,'ok'],'SMH':[13,None,'ok'],
                                                         'SOXL':[None,None,'multi']}}]
        profiles = {'SOXL':{'daily_single_session':True,'daily':[['2026-11-02',14],['2026-10-20',11]]},
                    'SOXX':{'daily':[['2026-10-20',27]]}}
        self.assertEqual(peer_signs({'sessions':editions,'profiles':profiles})['SOXX'],{'2026-11-02':2})

    def test_filing_groups_dedupe_later_amendments_and_same_filing_day(self):
        months = [['2024-01',10,'2024-04-20','original'], ['2024-02',11,'2024-04-20','original'],
                  ['2024-02',999,'2024-07-30','amendment'], ['2024-03',-3,'2024-05-21','later']]
        self.assertEqual(distinct_filings(months), [('2024-04-20','2024-02',11,'original'),
                                                     ('2024-05-21','2024-03',-3,'later')])

    def test_voice_replaces_tickers_and_decimal_without_editing_caption(self):
        caption = 'ETFのSOXXで、純資産比0.5％。N-PORTのNAVを確認。'
        self.assertEqual(reading(caption),'イーティーエフのソックスで、じゅんしさん比0てんごパーセント。エヌポートのきじゅんかがくを確認。')

    def test_audio_qc_catches_invalid_speech_and_silent_caption_interval(self):
        contaminated = np.ones(48000, dtype=np.float32)
        contaminated[12000] = np.nan
        with self.assertRaisesRegex(ValueError, 'non-finite'):
            clean(contaminated)
        audio = np.full(48000, .10, dtype='<f4')
        audio[24000:] = 0
        caption = 'WEBVTT\n\n00:00:00.600 --> 00:00:00.950\nSilent\n'
        from pathlib import Path
        with patch('gcfi.video.subprocess.check_output', return_value=audio.tobytes()):
            with self.assertRaisesRegex(ValueError, 'Inaudible'):
                verify_audio(Path('test.mp4'), caption)


if __name__ == '__main__':
    unittest.main()
