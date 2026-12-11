# Copyright 2026 Seedian
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from lxml import etree

from odoo.tests import TransactionCase

from .common import BejermanTestMixin

_MANAGER = "collection.group_collection_manager"
_USER = "collection.group_collection_user"
_MODULE = "collection_connector_bejerman"


class TestBejermanCustomerViews(BejermanTestMixin, TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.parent_menu = cls.env.ref(f"{_MODULE}.menu_bejerman_root")
        cls.menu = cls.env.ref(f"{_MODULE}.menu_bejerman_customer")
        cls.action = cls.env.ref(f"{_MODULE}.action_bejerman_customer")

    def test_bejerman_menu_groups_customers_and_debt(self):
        self.assertEqual(
            self.parent_menu.parent_id,
            self.env.ref("collection.menu_collection_root"),
        )
        self.assertEqual(self.parent_menu.name, "Bejerman")
        self.assertEqual(self.parent_menu.group_ids, self.env.ref(_MANAGER))
        debt_menu = self.env.ref(f"{_MODULE}.menu_bejerman_debt")
        self.assertEqual(self.parent_menu.child_id, self.menu | debt_menu)
        self.assertLess(self.menu.sequence, debt_menu.sequence)

    def test_customer_menu_visible_only_to_managers(self):
        manager = self._create_user("customer_manager", _MANAGER)
        user = self._create_user("customer_user", _USER)
        self.assertEqual(self.menu.name, "Bejerman Customers")
        self.assertEqual(self.menu.action, self.action)
        self.assertEqual(self.menu.group_ids, self.env.ref(_MANAGER))
        self.assertTrue(self.menu.group_ids & manager.all_group_ids)
        self.assertFalse(self.menu.group_ids & user.all_group_ids)
        self.assertFalse(self.parent_menu.group_ids & user.all_group_ids)

    def test_list_is_read_only_and_shows_customers(self):
        manager = self._create_user("customer_manager", _MANAGER)
        self.assertEqual(
            self.action.res_model, "collection.connector.bejerman.customer"
        )
        views = (
            self.env["collection.connector.bejerman.customer"]
            .with_user(manager)
            .get_views([(False, "list"), (False, "search")])
        )
        arch = etree.fromstring(views["views"]["list"]["arch"])
        for attr in ("create", "edit", "delete"):
            self.assertEqual(arch.get(attr), "false")
        names = arch.xpath("//field/@name")
        for name in (
            "customer_code",
            "name",
            "identification",
            "seller_code",
            "credit_total",
            "enabled",
        ):
            self.assertIn(name, names)

    def test_search_filters_disabled_customers(self):
        manager = self._create_user("customer_manager", _MANAGER)
        views = (
            self.env["collection.connector.bejerman.customer"]
            .with_user(manager)
            .get_views([(False, "search")])
        )
        arch = etree.fromstring(views["views"]["search"]["arch"])
        (disabled,) = arch.xpath("//filter[@name='disabled']")
        self.assertIn("enabled", disabled.get("domain"))

    def test_manager_reads_customer_snapshot(self):
        manager = self._create_user("customer_manager", _MANAGER)
        connector = self._make_connector()
        connector._bejerman_replace_snapshot(
            customers=[
                {"customer_code": "C1", "name": "Acme SA"},
                {"customer_code": "C2", "name": "Globex SRL"},
            ],
            debts=[],
            sellers=[],
        )
        customers = (
            self.env["collection.connector.bejerman.customer"]
            .with_user(manager)
            .search([("connector_id", "=", connector.id)])
        )
        self.assertEqual(customers.mapped("name"), ["Acme SA", "Globex SRL"])
