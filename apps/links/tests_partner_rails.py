"""A rail kept out of the default methods (a partner's XMR/ZEC-only rail) is not a payment link's either:
a link offering Monero would otherwise list it twice."""
from django.test import TestCase

from apps.links import methods
from apps.orgs.models import Organization
from apps.rails.models import RailAccount

BTCPAY = {"url": "https://btcpay.test", "store_id": "s"}


class PartnerRailNotOnLinksTest(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(slug="eu")
        self.shop = RailAccount.objects.create(org=self.org, kind="btcpay", label="B",
                                               assets=["BTC", "XMR", "ZEC"], config=dict(BTCPAY))
        self.partner = RailAccount.objects.create(org=self.org, kind="btcpay", label="P", assets=["XMR", "ZEC"],
                                                  config=dict(BTCPAY), offered_by_default=False)

    def test_resolve_skips_a_rail_not_offered_by_default(self):
        offered, _ = methods.resolve(self.org, methods.types_of(self.org), "EUR")
        self.assertIn(self.shop.method_key, offered)
        self.assertNotIn(self.partner.method_key, offered)

    def test_types_come_from_default_rails_only(self):
        self.shop.delete()
        self.assertFalse([t for t in methods.types_of(self.org) if t.startswith("btcpay:")])
