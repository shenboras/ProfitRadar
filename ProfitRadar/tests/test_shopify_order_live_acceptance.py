from unittest import TestCase

from profitradar.shopify_order_acceptance import verify_one_test_order
from profitradar.shopify_order_sync import ShopifyOrders
from .test_shopify_order_sync import SHOP, TestTransport, page, sample


class ShopifyOrderLiveAcceptanceTests(TestCase):
    def test_selects_one_order_and_checks_the_actual_calculation(self):
        transport = TestTransport()
        transport.pages = {None: page([sample(9) | {"test": True, "displayFinancialStatus": "PENDING"},
                                       sample(10), sample(11)])}
        result = verify_one_test_order(ShopifyOrders(SHOP, "test-token", opener=transport))
        self.assertEqual(result, ("gid://shopify/Order/10", 1, 0, 2, 13050, 8000, 2500, 2550, 2550))

    def test_stops_when_no_paid_test_order_is_available(self):
        transport = TestTransport()
        transport.pages = {None: page([])}
        with self.assertRaisesRegex(ValueError, "test siparişi bulunamadı"):
            verify_one_test_order(ShopifyOrders(SHOP, "test-token", opener=transport))
