import unittest
from .paid import active_license
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar.campaigns import load_campaigns
from profitradar.i18n import InputError
from profitradar.reports import calculate, examples


class CampaignTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(active_license())

    def test_invalid(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "campaigns.csv"
            for row in ["X,A,B", "1,A,B\n1,C,D", "1,,B", "1,A,", "1,A"]:
                path.write_text("order_id,channel,campaign\n" + row)
                with self.subTest(row=row), self.assertRaisesRegex(InputError, "satır"):
                    load_campaigns(path, {"1"})

    def test_standard(self) -> None:
        result = calculate("ads", examples("ads"))
        ad = result.advertising["EUR"]
        self.assertEqual((ad.total.spend, ad.total.before_ads, ad.total.contribution),
                         (7900, 14600, 6700))
        self.assertEqual([g.spend for g in ad.groups], [5000, 1700, 1200])
        self.assertEqual(sum(g.contribution for g in ad.groups), result.reports[0].contribution)
        self.assertEqual(sum(g.sales for g in ad.groups), 42500)

    def test_shopify(self) -> None:
        files = examples("shopify_ads")
        report = calculate("shopify_ads", files).advertising
        self.assertEqual(report["EUR"].total.contribution, 2700)
        self.assertEqual(report["USD"].total.spend, 0)
        del files["campaigns"]
        summary = calculate("shopify_ads", files).advertising["EUR"]
        self.assertEqual(summary.total.spend, 1700)
        self.assertIsNone(summary.groups[0].roas)
