"""Shopify Admin GraphQL transport for explicitly configured development shops."""
import json
import re
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .contracts import ContractError
from .i18n import InputError
from .reader import PRECISION, parse_amount

API_VERSION = "2026-10"
QUERY = """
query PriceTarget($id: ID!) {
  shop { myshopifyDomain currencyCode taxesIncluded plan { partnerDevelopment } }
  productVariant(id: $id) { id price product { id } }
}
"""
MUTATION = """
mutation ApplyVariantPrice($product: ID!, $variants: [ProductVariantsBulkInput!]!) {
  productVariantsBulkUpdate(productId: $product, variants: $variants, allowPartialUpdates: false) {
    productVariants { id price }
    userErrors { field message }
  }
}
"""


class ShopifyError(ContractError):
    """A Shopify result that cannot be safely used."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _ShopifyGraphQL:
    def __init__(self, shop, token, *, opener=None):
        if not isinstance(shop, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.myshopify\.com", shop):
            raise ValueError("Geçerli bir myshopify.com test mağazası gerekli.")
        if not isinstance(token, str) or not token or not token.isascii() or not token.isprintable() or token.strip() != token:
            raise ValueError("Shopify Admin erişim belirteci gerekli.")
        self.shop = shop
        self.token = token
        self.opener = opener or build_opener(_NoRedirect())

    def _graphql(self, query, variables):
        request = Request(
            f"https://{self.shop}/admin/api/{API_VERSION}/graphql.json",
            data=json.dumps(dict(query=query, variables=variables)).encode(),
            headers={"Content-Type": "application/json", "X-Shopify-Access-Token": self.token},
        )
        try:
            with self.opener.open(request, timeout=8) as response:
                result = json.loads(response.read(1_048_577))
            if not isinstance(result, dict) or result.get("errors") or not isinstance(result.get("data"), dict):
                raise ValueError
            return result["data"]
        except (OSError, ValueError, RecursionError):
            raise ShopifyError("Shopify yanıtı doğrulanamadı.") from None


class ShopifyPrices(_ShopifyGraphQL):
    def __init__(self, shop, token, variants, *, opener=None):
        super().__init__(shop, token, opener=opener)
        if (not isinstance(variants, dict) or not variants or
                not all(isinstance(value, str) and re.fullmatch(r"gid://shopify/ProductVariant/[0-9]+", value)
                        for value in variants.values()) or len(set(variants.values())) != len(variants)):
            raise ValueError("SKU başına benzersiz Shopify ProductVariant GID eşlemesi gerekli.")
        self.variants = variants.copy()

    def read(self, variant, currency):
        gid = self.variants.get(variant)
        if gid is None:
            raise ShopifyError("Bu SKU için Shopify test varyantı eşlenmemiş.")
        data = self._graphql(QUERY, {"id": gid})
        try:
            shop = data["shop"]
            if shop["myshopifyDomain"] != self.shop or shop["plan"]["partnerDevelopment"] is not True:
                raise ShopifyError("Shopify mağazası geliştirme mağazası olarak doğrulanamadı.")
            if shop["currencyCode"] != currency or shop["taxesIncluded"] is not False:
                raise ShopifyError("Shopify para birimi veya vergi esası fiyat senaryosuyla uyuşmuyor.")
            remote = data["productVariant"]
            product = remote["product"]["id"]
            if remote["id"] != gid or not re.fullmatch(r"gid://shopify/Product/[0-9]+", product):
                raise ValueError
            digits = PRECISION[currency]
            # Shopify may return trailing decimal zeroes even for zero-decimal currencies.
            price = remote["price"]
            if "." in price:
                whole, fraction = price.split(".", 1)
                fraction = fraction.rstrip("0")
                price = f"{whole}.{fraction}" if fraction else whole
            units = str(parse_amount(price, digits, "price"))
        except ShopifyError:
            raise
        except (KeyError, TypeError, ValueError, InputError):
            raise ShopifyError("Shopify varyantı veya fiyatı doğrulanamadı.") from None
        return dict(shop=self.shop, variant_gid=gid, product_gid=product, price=units)

    def write(self, target, currency, price):
        digits = PRECISION[currency]
        whole, fraction = divmod(int(price), 10 ** digits)
        amount = f"{whole}.{fraction:0{digits}d}" if digits else str(whole)
        data = self._graphql(MUTATION, {"product": target["product_gid"], "variants": [
            {"id": target["variant_gid"], "price": amount}
        ]})
        payload = data.get("productVariantsBulkUpdate")
        if not isinstance(payload, dict) or payload.get("userErrors") != []:
            raise ShopifyError("Shopify fiyat yazımını doğrulamadı.")
