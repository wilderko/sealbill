"""`rail_assets`: an invoice that offers only the issuer's rails for those coins (a partner's
XMR/ZEC-only order on liberation.services). Resolved against the issuer the US rule picks, so a
US tax resident's invoice gets the US-resident issuer's rail."""
from apps.api.tests import LINE, ApiBase
from apps.invoices.models import Invoice
from apps.portal.crypto import options
from apps.rails.models import RailAccount

BTCPAY = {"url": "https://btcpay.test", "store_id": "s"}


def btcpay(org, assets, **extra):
    return RailAccount.objects.create(org=org, kind="btcpay", label="B", assets=assets, config=dict(BTCPAY),
                                      **extra)


class RailAssetsTests(ApiBase):
    def setUp(self):
        super().setUp()
        self.client, _, _ = self.client_for()
        self.all_coins = btcpay(self.org, ["BTC", "XMR", "ZEC"])
        self.xmr_zec = btcpay(self.org, ["XMR", "ZEC"], offered_by_default=False)
        self.us_xmr_zec = btcpay(self.us, ["XMR", "ZEC"], offered_by_default=False)

    def post(self, us=False, ref="ref-1", **extra):
        contact = {"email": "x@example.com", **({"us_tax_resident": "yes"} if us else {})}
        return self.client.post("/api/v1/invoices", {
            "contact": contact, "currency": "EUR", "lines": [dict(LINE)], "external_reference": ref, **extra,
        }, format="json")

    def test_resolves_to_the_issuers_xmr_zec_rail_only(self):
        r = self.post(rail_assets=["XMR", "ZEC"])
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["offered_methods"], [f"rail:{self.xmr_zec.pk}"])

    def test_us_resident_gets_the_us_issuers_rail(self):
        r = self.post(us=True, rail_assets=["XMR", "ZEC"])
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["offered_methods"], [f"rail:{self.us_xmr_zec.pk}"])
        self.assertEqual(Invoice.objects.get().org, self.us)

    def test_a_rail_with_btc_is_not_resolved_for_xmr_zec(self):
        self.xmr_zec.delete()
        r = self.post(rail_assets=["XMR", "ZEC"])
        self.assertEqual(r.status_code, 409, r.content)
        self.assertEqual(r.json()["error"], "no_methods")

    def test_an_inactive_rail_is_not_resolved(self):
        RailAccount.objects.filter(pk=self.xmr_zec.pk).update(active=False)
        self.assertEqual(self.post(rail_assets=["XMR", "ZEC"]).status_code, 409)

    def test_nothing_resolved_is_409_and_makes_no_invoice(self):
        r = self.post(rail_assets=["BTC"])
        self.assertEqual(r.status_code, 409, r.content)
        self.assertEqual(r.json()["error"], "no_methods")
        self.assertEqual(Invoice.objects.count(), 0)

    def test_with_method_kinds_or_offered_methods_is_400(self):
        for extra in ({"method_kinds": ["rail"]}, {"offered_methods": [f"rail:{self.all_coins.pk}"]}):
            with self.subTest(extra=extra):
                r = self.post(rail_assets=["XMR", "ZEC"], **extra)
                self.assertEqual(r.status_code, 400, r.content)
                self.assertEqual(r.json()["error"], "methods_conflict")

    def test_unknown_asset_or_empty_is_400(self):
        for assets in (["DOGE"], []):
            with self.subTest(assets=assets):
                self.assertEqual(self.post(rail_assets=assets).status_code, 400)

    def test_replay_with_other_assets_is_409(self):
        self.assertEqual(self.post(rail_assets=["XMR", "ZEC"]).status_code, 201)
        self.assertEqual(self.post(rail_assets=["ZEC"]).status_code, 409)
        self.assertEqual(self.post(rail_assets=["ZEC", "XMR"]).status_code, 200)

    def test_pay_page_offers_only_xmr_and_zec(self):
        r = self.post(rail_assets=["XMR", "ZEC"])
        s = self.client.post(f"/api/v1/invoices/{r.json()['id']}/send", {"email_client": False}, format="json")
        self.assertEqual(s.status_code, 200, s.content)
        self.assertEqual({o["asset"] for o in options(Invoice.objects.get())}, {"XMR", "ZEC"})
