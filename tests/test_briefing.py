import unittest
from datetime import date, timedelta
from unittest.mock import patch
from urllib.error import HTTPError

from gcfi.market_reference import research_reference
from gcfi.patterns import LICENSE, forward_report, parse_index, pattern_report
from gcfi.reports import brief, daily_text, weekly_text
from gcfi.taiwan import JAPAN, collect_brokers, institution_rows, quote_rows

TODAY = date(2026, 11, 29)
CREDIT = {'license': LICENSE}


class BriefingTest(unittest.TestCase):
    def test_calculated_index_only_discards_vendor_close_and_requires_licence(self):
        days = [(date(2025, 1, 1) + timedelta(days=i)).isoformat() for i in range(40)]
        doc = {'cite': {'publisher': 'ETFIQ', 'class': 'mixed', 'license': LICENSE,
                        'etfiq_fields': ['tri'], 'page': 'https://etfiq.com/funds/spy'},
               'ticker': 'SPY', 'dates': days, 'tri': list(range(100, 140)),
               'close': ['RESTRICTED'] * 40}
        results = parse_index(doc, 'SPY', TODAY)
        self.assertNotIn('RESTRICTED', str(results))
        self.assertEqual(results['points'][days[-1]], 139)
        doc['cite']['etfiq_fields'] = []
        with self.assertRaises(ValueError):
            parse_index(doc, 'SPY', TODAY)

    def test_weekly_requires_all_published_sessions_and_product_keeps_research_status(self):
        sessions = [{
            'date': '2026-11-24', 'source': 'https://etfiq.com/daily', 'retrieved_at': 'first',
            'funds': {'A': [10, None, 'ok'], 'B': [99, None, 'ok']},
        }, {
            'date': '2026-11-25', 'source': 'https://etfiq.com/daily', 'retrieved_at': 'last',
            'funds': {'A': [-3, None, 'ok'], 'B': [None, None, 'missing']},
        }]
        data = {'sessions': sessions, 'labels': {'A': {}, 'B': {}}, 'metrics': {}, 'state': 'ok',
                'credit': CREDIT, 'trade_status': 'NO TRADE'}
        report = brief(data, pattern_report({}, {}), {})
        self.assertEqual(report['net_usd'], -3)
        self.assertEqual(report['week']['net_usd'], 7)
        self.assertEqual(report['week']['coverage'], 1)
        for text in (daily_text(report), weekly_text(report)):
            self.assertIn('NO TRADE', text)
            self.assertIn(LICENSE, text)
            self.assertIn('研究中', text)

    def test_pattern_event_labels_remain_observational_and_nonoverlapping(self):
        calendar = [(date(2025, 1, 1) + timedelta(days=i)).isoformat() for i in range(200)]
        flow = [[day, 100. if i % 5 == 0 else -1.] for i, day in enumerate(calendar)]
        idx = {'source': 'https://etfiq.com/funds/spy', 'as_of': calendar[-1],
               'points': dict(zip(calendar, range(100, 300)))}
        result = pattern_report({'SPY': {'daily': flow}}, {'SPY': idx})
        item = next(row for row in result if row['key'] == 'inflow')
        self.assertGreater(item['sample'], 0)
        self.assertLess(item['sample'], item['occurrences'])
        self.assertEqual(item['win_rate'], 1.)
        self.assertEqual(item['status'], '研究中')
        self.assertIsNone(item['adjusted_p'])
        self.assertTrue(all({'entry','exit','signal','return'} == set(row) for row in item['failures']))

    def test_forward_rule_seals_first_edition_and_waits_for_future_returns(self):
        calendar = [(date(2025, 1, 1) + timedelta(days=i)).isoformat() for i in range(55)]
        origin, seen, later = calendar[25], calendar[27], calendar[36]
        observed = seen + 'T12:00:00+00:00'
        tape = {'checked_at': observed, 'feed': 'fetched',
                'observations': {origin: [{'observed_at': observed, 'funds': {'SPY': [100., None, 'ok']}},
                                          {'funds': {'SPY': [-100., None, 'ok']}}]}}
        profile = {'SPY': {'daily': [[day, i % 2] for i, day in enumerate(calendar)]}}
        points = [100 + i for i in range(55)]
        study = forward_report(None, tape, profile, {
            'SPY': {'points': dict(zip(calendar[:28], points)), 'as_of': seen, 'source': 'ETFIQ'}
        }, observed)
        self.assertEqual(len(study['cases']), 1)
        case = study['cases'][0]
        self.assertEqual(case['signal'], origin)
        self.assertEqual(case['features']['flow_usd'], 100.)
        self.assertIsNone(case['result'])
        tape['checked_at'] = later + 'T12:00:00+00:00'
        next_study = forward_report(study, tape, profile, {
            'SPY': {'points': dict(zip(calendar[:37], points)), 'as_of': later, 'source': 'ETFIQ'}
        }, tape['checked_at'])
        self.assertEqual(len(next_study['cases']), 1)
        self.assertEqual(case['result']['entry'], calendar[28])
        self.assertEqual(case['result']['exit'], calendar[33])

    @patch('gcfi.taiwan.download', side_effect=HTTPError('https://example.com', 403, 'Forbidden', None, None))
    def test_broker_unverified_record_is_safe_to_retry(self, _download):
        original = collect_brokers({}, TODAY)
        self.assertEqual(collect_brokers(original, TODAY), original)
        broker, source = next(iter(JAPAN.items()))
        original[broker].update(status='listed', retrieved_at='2026-11-27T12:00:00+00:00', source=source)
        self.assertEqual(collect_brokers(original, TODAY)[broker]['status'], 'archived')

    def test_tpex_derives_net_from_actual_categories_and_rejects_disagreement(self):
        quotes, trades = [], []
        for i in range(100):
            code = str(4500 + i)
            quotes.append({'Date': '1151127', 'SecuritiesCompanyCode': code, 'CompanyName': 'Example',
                           'Open': '25', 'Close': '26', 'TradingShares': '2500', 'TransactionAmount': '64000'})
            trades.append({'Date': '1151127', 'SecuritiesCompanyCode': code,
                           'ForeignInvestorsInclude MainlandAreaInvestors-Difference': '-12',
                           'SecuritiesInvestmentTrustCompanies-Difference': '20',
                           'Dealers-Difference': '1', 'TotalDifference': '9'})
        self.assertEqual(quote_rows(quotes, 'tpex', TODAY)['rows']['4500']['volume'], 2500)
        self.assertEqual(institution_rows(trades, TODAY)['rows']['4500'], [-12, 20, 1, 9])
        trades[20]['TotalDifference'] = '0'
        with self.assertRaises(ValueError):
            institution_rows(trades, TODAY)

    def test_taiwan_lead_excludes_flow_seen_after_the_outcome_market_open(self):
        day = '2026-11-26'
        next_day = '2026-11-27'
        tape = {day: {'rows': {'8069': [50., 52., 1000., 15, '2026-11-27T10:00:00+08:00', None, None]}},
                next_day: {'rows': {'8069': [55., 58., 1000., None, None, None, None]}}}
        self.assertEqual(research_reference(tape, '8069')['lead'][0]['n'], 0)
        tape[day]['rows']['8069'][4] = '2026-11-26T18:00:00+08:00'
        self.assertEqual(research_reference(tape, '8069')['lead'][0]['n'], 1)
        self.assertIsNone(research_reference(tape, '8069')['lead'][0]['pearson'])
