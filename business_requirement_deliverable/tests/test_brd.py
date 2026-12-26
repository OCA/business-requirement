# Copyright 2017-2019 Elico Corp (https://www.elico-corp.com).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo import fields
from odoo.exceptions import UserError

from odoo.addons.business_requirement.tests.test_br import BusinessRequirementTestBase


class BusinessRequirementDeliverableTest(BusinessRequirementTestBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner_a = (
            cls.env["res.partner"]
            .with_context(res_partner_search_mode="customer")
            .create(
                {"name": "Your company test", "email": "your.company@your-company.com"}
            )
        )
        cls.br.write(
            {
                "partner_id": cls.partner_a.id,
                "deliverable_lines": [
                    (
                        0,
                        0,
                        {
                            "name": "deliverable line1",
                            "user_case": "mock case",
                            "proposed_solution": "mock proposed_solution",
                            "qty": 1.0,
                            "sale_price_unit": 900,
                            "uom_id": 1,
                            "business_requirement_id": cls.br.id,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "name": "deliverable line2",
                            "user_case": "mock case",
                            "proposed_solution": "mock proposed_solution",
                            "qty": 1.0,
                            "sale_price_unit": 1100,
                            "uom_id": 1,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "name": "deliverable line3",
                            "user_case": "mock case",
                            "proposed_solution": "mock proposed_solution",
                            "qty": 1.0,
                            "sale_price_unit": 1300,
                            "uom_id": 1,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "name": "deliverable line4",
                            "user_case": "mock case",
                            "proposed_solution": "mock proposed_solution",
                            "qty": 1.0,
                            "sale_price_unit": 1500,
                            "uom_id": 1,
                        },
                    ),
                ],
            }
        )
        cls.uom_hour_id = cls.env.ref("uom.product_uom_hour").id
        cls.uom_day_id = cls.env.ref("uom.product_uom_day").id
        # Product Created A, B
        cls.ProductObj = cls.env["product.product"]
        cls.productA = cls.ProductObj.create(
            {
                "name": "Product A",
                "uom_id": cls.uom_hour_id,
                "uom_po_id": cls.uom_hour_id,
                "lst_price": 500,
                "standard_price": 450,
            }
        )
        cls.productB = cls.ProductObj.create(
            {
                "name": "Product B",
                "uom_id": cls.uom_hour_id,
                "uom_po_id": cls.uom_hour_id,
                "lst_price": 600,
                "standard_price": 550,
            }
        )

    def test_commercial_fields(self):
        self.assertTrue(
            "property_product_estimation_pricelist"
            in (self.br.partner_id._commercial_fields())
        )

    def test_get_cost_total(self):
        # Without pricelist the deliverables are in the company currency
        self.assertFalse(self.br.pricelist_id)
        self.assertEqual(self.br.total_revenue, 4800.0)
        self.assertEqual(self.br.company_currency_id, self.br.company_id.currency_id)

    def test_get_cost_total_pricelist_currency(self):
        company = self.br.company_id
        pricelist_hkd = self.env.ref("business_requirement_deliverable.brpricelist0")
        currency_hkd = pricelist_hkd.currency_id
        self.assertNotEqual(currency_hkd, company.currency_id)
        self.env["res.currency.rate"].create(
            {
                "name": fields.Date.today(),
                "rate": 10.0,
                "currency_id": currency_hkd.id,
                "company_id": company.id,
            }
        )
        # The deliverables are priced with the requirement pricelist, so the
        # total is converted from its currency, whatever the default pricelist
        # of the customer is
        self.br.pricelist_id = pricelist_hkd
        total = currency_hkd._convert(
            4800.0, company.currency_id, company, fields.Date.today()
        )
        self.assertNotEqual(total, 4800.0)
        self.assertEqual(self.br.total_revenue, total)

    def test_compute_price_total(self):
        for line in self.br.deliverable_lines:
            if line.name == "deliverable line1":
                self.assertEqual(line.price_total, 900.0)
            elif line.name == "deliverable line2":
                self.assertEqual(line.price_total, 1100.0)
            elif line.name == "deliverable line3":
                self.assertEqual(line.price_total, 1300.0)
            elif line.name == "deliverable line4":
                self.assertEqual(line.price_total, 1500.0)

    def test_compute_business_requirement_dl_rl(self):
        self.assertEqual(self.br.dl_count, 4)
        self.br.portal_published = True
        # unpublish one deliverable
        self.br.deliverable_lines[0].portal_published = False
        self.assertEqual(self.br.dl_count, 4)
        self.assertEqual(self.br.dl_count_portal_published, 3)

    def test_open_business_requirement_dl(self):
        self.return_action = self.br.open_deliverable_line()
        self.assertTrue(self.return_action["type"], "ir.actions.act_window")

    def test_compute_dl_total_revenue(self):
        self.dl_total_revenue = sum(self.br.deliverable_lines.mapped("price_total"))
        self.assertEqual(self.dl_total_revenue, 4800.0)

    def test_compute_currency_id(self):
        if not self.br.pricelist_id:
            self.assertEqual(self.br.currency_id, self.env.user.company_id.currency_id)
        self.pricelist_id = self.env.ref(
            "business_requirement_deliverable.brpricelist0"
        ).id
        self.br.write({"pricelist_id": self.pricelist_id})
        self.assertEqual(self.br.currency_id.name, "HKD")

    def test_deliverable_compute_currency_id(self):
        if not self.br.pricelist_id:
            for line in self.br.deliverable_lines:
                line._compute_currency_id()
                self.assertEqual(line.currency_id, self.env.user.company_id.currency_id)
        self.pricelist_id = self.env.ref(
            "business_requirement_deliverable.brpricelist0"
        ).id
        self.br.write({"pricelist_id": self.pricelist_id})
        for line in self.br.deliverable_lines:
            line._compute_currency_id()
            self.assertEqual(line.currency_id.name, "HKD")

    def test_product_id_change(self):
        for line in self.br.deliverable_lines:
            line.write({"product_id": self.productA.id, "name": ""})
            description = ""
            sale_price_unit = 0
            product = self.productA

            if product:
                description = product.display_name
                sale_price_unit = product.list_price

            if product.description_sale:
                description += "\n" + product.description_sale

            sale_price_unit = line.product_id.list_price
            line.business_requirement_id.onchange_partner_id()

            pricelist = line.business_requirement_id.pricelist_id
            if pricelist:
                sale_price_unit = pricelist._get_product_price(
                    product=line.product_id,
                    quantity=line.qty,
                    uom=line.uom_id,
                    date=fields.Date.context_today(line),
                )
            line.product_id_change()
            self.assertEqual(line.name, description)
            self.assertEqual(line.uom_id.id, self.productA.uom_id.id)
            self.assertEqual(line.sale_price_unit, sale_price_unit)

    def test_product_id_change_with_pricelist(self):
        self.partner = (
            self.env["res.partner"]
            .with_context(res_partner_search_mode="customer")
            .create(
                {"name": "Your company test", "email": "your.company@your-company.com"}
            )
        )
        self.br.write({"partner_id": self.partner.id})
        for line in self.br.deliverable_lines:
            line.write({"product_id": self.productA.id})
            description = ""
            product = self.productA
            if product:
                description = product.display_name
            if product.description_sale:
                description += "\n" + product.description_sale
            line.business_requirement_id.onchange_partner_id()
            line.product_id_change()
            self.assertEqual(line.uom_id.id, self.productA.uom_id.id)
            expected_price = (
                line.business_requirement_id.pricelist_id._get_product_price(
                    product=product,
                    quantity=line.qty,
                    uom=line.uom_id,
                    date=fields.Date.context_today(line),
                )
            )
            self.assertEqual(line.sale_price_unit, expected_price)

    def test_product_id_change_description_sale(self):
        self.productA.write({"description_sale": "Sales Description Product A"})
        for line in self.br.deliverable_lines:
            if not line.name:
                line.write({"product_id": self.productA.id})
                line.product_id_change()
                self.assertTrue(self.productA.description_sale in line.name)

    def test_product_uom_change(self):
        for line in self.br.deliverable_lines:
            line.write({"product_id": self.productA.id})
            line.product_id_change()
            line.write({"uom_id": self.uom_day_id})
            self.sale_price_unit = line.sale_price_unit
            line.product_uom_change()
            self.assertEqual(line.sale_price_unit, 4000.0)

    def test_compute_display_name(self):
        line = self.br.deliverable_lines[0]
        line.section_id = False
        self.assertEqual(line.display_name, f"#{line.sequence}: {line.name}")
        section = self.env["business.requirement.deliverable.section"].create(
            {"name": "Section A"}
        )
        line.section_id = section
        self.assertEqual(
            line.display_name, f"[Section A] #{line.sequence}: {line.name}"
        )

    def test_get_total_by_section(self):
        section = self.env["business.requirement.deliverable.section"].create(
            {"name": "Section A"}
        )
        lines = self.br.deliverable_lines
        lines[0].section_id = section
        totals = dict(self.br.get_total_by_section())
        self.assertEqual(totals["Section A"], lines[0].price_total)
        # lines without a section are grouped under "Others"
        self.assertEqual(totals["Others"], sum(lines[1:].mapped("price_total")))

    def test_copy_keeps_followers_and_deliverables(self):
        partner = self.env["res.partner"].create({"name": "Follower"})
        self.br.message_subscribe(partner_ids=partner.ids)
        new_br = self.br.copy()
        self.assertEqual(new_br.name, f"{self.br.name} (copy)")
        self.assertIn(partner, new_br.message_partner_ids)
        self.assertEqual(len(new_br.deliverable_lines), len(self.br.deliverable_lines))
        # names are preserved instead of being suffixed with "(copy)"
        self.assertEqual(
            sorted(new_br.deliverable_lines.mapped("name")),
            sorted(self.br.deliverable_lines.mapped("name")),
        )

    def test_copy_multi_record(self):
        br2 = self.br.copy()
        new_brs = (self.br + br2).copy()
        self.assertEqual(len(new_brs), 2)
        for source, new_br in zip(self.br + br2, new_brs, strict=True):
            self.assertEqual(new_br.name, f"{source.name} (copy)")
            self.assertEqual(
                len(new_br.deliverable_lines), len(source.deliverable_lines)
            )

    def test_copy_with_explicit_deliverable_lines(self):
        new_br = self.br.copy({"deliverable_lines": []})
        self.assertFalse(new_br.deliverable_lines)

    def test_message_subscribe_propagates_to_deliverables(self):
        partner = self.env["res.partner"].create({"name": "Follower"})
        self.br.message_subscribe(partner_ids=partner.ids)
        for line in self.br.deliverable_lines:
            self.assertIn(partner, line.message_partner_ids)
        self.br.message_unsubscribe(partner_ids=partner.ids)
        for line in self.br.deliverable_lines:
            self.assertNotIn(partner, line.message_partner_ids)

    def test_portal_publish_button(self):
        line = self.br.deliverable_lines[0]
        published = line.portal_published
        line.portal_publish_button()
        self.assertEqual(line.portal_published, not published)

    def test_partner_id_change(self):
        self.partner = (
            self.env["res.partner"]
            .with_context(res_partner_search_mode="customer")
            .create(
                {"name": "Your company test", "email": "your.company@your-company.com"}
            )
        )
        self.br.write({"partner_id": self.partner.id})
        with self.assertRaises(UserError):
            self.br.partner_id_change()
