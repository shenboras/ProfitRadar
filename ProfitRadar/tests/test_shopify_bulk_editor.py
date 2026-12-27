from concurrent.futures import ThreadPoolExecutor
import io
import json
import unittest

from profitradar.contracts import ContractError
from profitradar.shopify_bulk_editor import ShopifyBulkEditor
from profitradar.shopify_prices import ShopifyPrices
from . import test_bulk_editor


class FakeShopify:
    shop = "nexvora-test.myshopify.com"
    gid = "gid://shopify/ProductVariant/42"
    product = "gid://shopify/Product/9"

    def __init__(self):
        self.price = "80.00"
        self.development = True
        self.mutations = []
        self.mode = "ok"

    def open(self, request, *, timeout):
        assert request.full_url == "https://" + self.shop + "/admin/api/2026-10/graphql.json"
        assert request.get_header("X-shopify-access-token") == "test-token"
        data = json.loads(request.data)
        variables = data["variables"]
        if "mutation ApplyVariantPrice" in data["query"]:
            self.mutations.append(variables)
            if self.mode != "unconfirmed":
                self.price = variables["variants"][0]["price"]
            if self.mode != "ok":
                raise TimeoutError
            response = dict(productVariantsBulkUpdate=dict(userErrors=[], productVariants=[
                dict(id=self.gid, price=self.price)]))
        else:
            assert variables == {"id": self.gid}
            response = dict(shop=dict(myshopifyDomain=self.shop, currencyCode="EUR", taxesIncluded=False,
                                      plan=dict(partnerDevelopment=self.development)),
                            productVariant=dict(id=self.gid, price=self.price, product=dict(id=self.product)))
        return io.BytesIO(json.dumps({"data": response}).encode())


class ShopifyBulkEditorTests(unittest.TestCase):
    def setUp(self):
        setup = test_bulk_editor.BulkEditorTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.scope = setup.scope
        self.series = setup.series
        self.inputs = setup.inputs
        self.database = setup.editor.database
        self.local = setup.editor
        self.shop = FakeShopify()
        self.adapter = ShopifyPrices(self.shop.shop, "test-token", {"A": self.shop.gid}, opener=self.shop)
        self.editor = ShopifyBulkEditor(self.database, self.adapter)

    def preview(self):
        return self.editor.propose_price(*self.scope, self.series, self.inputs)

    def apply(self, proposal, *, confirmed=True, service=None):
        editor = service or self.editor
        return editor.apply_price(*self.scope, self.series, proposal["proposal_id"], confirmed=confirmed,
                                  proposed_price=proposal["proposed_price"])

    def test_explicit_confirmation_and_concurrent_replay(self):
        proposal = self.preview()
        self.assertEqual(proposal["current_price"], "8000")
        with self.assertRaisesRegex(ContractError, "açık onay"):
            self.apply(proposal, confirmed=False)
        self.assertEqual(self.shop.mutations, [])
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: self.apply(proposal), range(8)))
        self.assertEqual(self.apply(proposal)["state"], "verified")
        self.assertEqual(self.shop.mutations, [
            {"product": self.shop.product, "variants": [{"id": self.shop.gid, "price": "92.87"}]},
        ])
        self.assertEqual(self.local.propose_price(*self.scope, self.series, self.inputs)["current_price"], "8000")

    def test_lost_response_reconciles_without_second_mutation(self):
        proposal = self.preview()
        self.shop.mode = "lost"
        self.assertEqual(self.apply(proposal)["state"], "verified")
        reopened = ShopifyBulkEditor(self.database, self.adapter)
        self.assertEqual(self.apply(proposal, service=reopened)["state"], "verified")
        self.assertEqual(len(self.shop.mutations), 1)

    def test_unconfirmed_result_and_new_proposal_do_not_resend(self):
        proposal, other = self.preview(), self.preview()
        self.shop.mode = "unconfirmed"
        self.assertEqual(self.apply(proposal)["state"], "pending")
        reopened = ShopifyBulkEditor(self.database, self.adapter)
        self.assertEqual(self.apply(proposal, service=reopened)["state"], "pending")
        with self.assertRaisesRegex(ContractError, "henüz doğrulanmadı"):
            self.apply(other, service=reopened)
        self.assertEqual(len(self.shop.mutations), 1)

    def test_production_and_stale_prices_are_rejected(self):
        self.shop.development = False
        with self.assertRaisesRegex(ContractError, "geliştirme mağazası"):
            self.preview()
        self.shop.development = True
        proposal = self.preview()
        self.shop.price = "81.00"
        with self.assertRaisesRegex(ContractError, "fiyatı veya varyantı değişti"):
            self.apply(proposal)
        with self.assertRaisesRegex(ContractError, "Shopify test mağazası"):
            self.apply(proposal, service=self.local)
        self.assertEqual(self.shop.mutations, [])
