"""Regression checks for ETF identity, time separation, and allocation claims."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from gcfi.structure import Observation, allocations, emitted, independent_peer, matched, nonoverlap, research


def sample(day='2026-05-01', stop='2026-05-08', ticker='IHI', reaction=.004):
    return Observation(day, ticker, day, stop, '下落', reaction, .01, -2.1, 1.8, -1.1, .06, .04,
                       -20_000_000,12_000_000,-10_000_000)


class StructuralTests(unittest.TestCase):
    def test_six_phenomena_are_not_conflated_by_price_direction(self):
        original=sample()
        self.assertTrue(emitted(original,'outflow_resilience',1))
        self.assertFalse(emitted(original,'inflow_resistance',-1))
        self.assertTrue(emitted(original,'flow_leads_down',-1))
        self.assertTrue(emitted(original,'multi_out',-1))
        self.assertTrue(emitted(original,'reversal_down',-1))
        self.assertFalse(emitted(replace(original,reaction=-.01),'outflow_resilience',1))
        self.assertFalse(emitted(replace(original,peer_z=None),'multi_out',-1))
        self.assertFalse(emitted(replace(original,flow_usd=10_000_000),'outflow_resilience',1))
        self.assertFalse(emitted(replace(original,peer_flow_usd=10_000_000),'multi_out',-1))

    def test_issuer_aliases_do_not_count_as_independent_funds(self):
        etfs={'labels':{'IHI':{'issuer':'iShares'}, 'XHE':{'issuer':'BlackRock'}}}
        self.assertIsNone(independent_peer('IHI',etfs,{}))
        etfs['labels']['XHE']['issuer']='State Street'
        self.assertEqual(independent_peer('IHI',etfs,{}),'XHE')
        del etfs['labels']['XHE']['issuer']
        self.assertIsNone(independent_peer('IHI',etfs,{}))

    def test_controls_and_signals_have_no_overlapping_return_windows(self):
        a=sample()
        other=replace(a,ticker='SPY',z=-2.8)
        later=sample('2026-05-11','2026-05-18')
        overlap=replace(a,day='2026-05-04',entry='2026-05-04',z=.2,reaction=.003)
        control=replace(a,day='2026-05-19',entry='2026-05-19',exit='2026-05-26',z=.2,reaction=.003)
        invalid=replace(control,day='2026-06-01',entry='2026-06-01',exit='2026-06-08',ticker='SPY')
        self.assertEqual(nonoverlap([a,other,later]),[other,later])
        self.assertEqual(matched([a,later],[overlap,control,invalid]),[(a,control)])

    def test_concentration_uses_the_subject_contribution_and_keeps_provenance(self):
        source={'ticker':'IHI','flow':-200.,'source':'https://sec.gov/filing','as_of':'2025-12-30',
                'accepted':'2026-01-20T13:00:00-05:00'}
        rows=[{'name':f'Company {i}','security_id':str(i),'contributions':[
            {'ticker':'IHI','estimated':-float(i)}, {'ticker':'XLV','estimated':-20000.}]}
            for i in range(1,10)]
        observed=allocations('IHI',{'date':'2026-05-01','sources':[source],'rows':rows})
        self.assertEqual(observed['count'],9)
        self.assertAlmostEqual(observed['top_two_share'],17/45)
        self.assertAlmostEqual(observed['coverage'],45/200)
        self.assertEqual(observed['source'],source['source'])
        self.assertEqual(observed['top'][0]['name'],'Company 9')

    def test_multiple_testing_counts_all_eight_prespecified_conditions(self):
        def cohort_result(_rows, key, _direction):
            pvalue = {'outflow_resilience': .006, 'inflow_resistance': .008}.get(key)
            count = 30 if pvalue is not None else 0
            return {'pairs':count, 'non_tied_pairs':count, 'effect_pp':1., 'p':pvalue}

        with patch('gcfi.structure.observations', return_value=([], {})), \
                patch('gcfi.structure.cohort', side_effect=cohort_result):
            studies = research({}, {}, {}, '2026-11-25')['hypotheses']
        self.assertAlmostEqual(studies[0]['adjusted_p'], .048)
        self.assertAlmostEqual(studies[1]['adjusted_p'], .056)
        self.assertIsNone(studies[2]['adjusted_p'])


if __name__ == '__main__':
    unittest.main()
