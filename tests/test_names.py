import unittest

from gcfi.names import describe_funds, equity_label, fund_label


class NamesTest(unittest.TestCase):
    def test_formal_name_identity_and_japanese_description_are_separate(self):
        labels = {'IHI': {'name':'iShares U.S. Medical Devices ETF'}, 'ABC': {
            'name':'Fund Trading Name','asset':'bonds','segment':'government-short'}}
        describe_funds(labels)
        self.assertEqual(labels['IHI']['name'],'iShares U.S. Medical Devices ETF')
        self.assertEqual(fund_label('IHI',labels),'IHI（米国医療機器株ETF）')
        self.assertEqual(labels['IHI']['instrument_id'],'US:ETF:IHI')
        self.assertEqual(labels['ABC']['ja'],'短期国債ETF')
        self.assertIsNone(labels['ABC']['country_ja'])

    def test_unknown_product_and_equity_preserve_the_source_identity(self):
        labels = {'NEW': {'name':'Opaque issuer title'}}
        describe_funds(labels)
        self.assertEqual(labels['NEW']['ja_basis'],'未確認')
        self.assertEqual(fund_label('NEW',labels),'NEW（投資対象未確認）')
        self.assertEqual(equity_label('Unknown issuer','XYZ'),'XYZ（日本語名未確認）')
