# Copyright 2021 Tecnativa - Víctor Martínez
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from lxml import html

import odoo.tests
from odoo.tests.common import new_test_user


@odoo.tests.tagged("post_install", "-at_install")
class BusinessRequirementPortal(odoo.tests.HttpCase):
    def setUp(self):
        super().setUp()
        self.portal_user = new_test_user(
            self.env, login="br_portal_user", groups="base.group_portal"
        )
        self.br = self.env["business.requirement"].create(
            {"description": "test", "portal_published": True}
        )
        self.br.message_subscribe(partner_ids=self.portal_user.partner_id.ids)

    def test_portal_list_single_breadcrumb_in_searchbar(self):
        """The list renders one breadcrumb, inside the searchbar"""
        self.authenticate(self.portal_user.login, self.portal_user.login)
        page = self.url_open("/my/business_requirements")
        self.assertEqual(page.status_code, 200)
        tree = html.fromstring(page.content)
        breadcrumb = (
            "contains(concat(' ', normalize-space(@class), ' '), ' breadcrumb ')"
        )
        self.assertEqual(len(tree.xpath(f"//ol[{breadcrumb}]")), 1)
        in_navbar = tree.xpath(
            f"//nav[contains(@class, 'o_portal_navbar')]//ol[{breadcrumb}]"
        )
        self.assertEqual(len(in_navbar), 1)
        self.assertIn("Business Requirements", in_navbar[0].text_content())

    def test_tour(self):
        self.start_tour(
            "/", "business_requirement_portal_tour", login=self.portal_user.login
        )

    def test_portal_assigned_to_shows_the_responsible_user(self):
        """The portal credits the responsible user, not the record owner"""
        owner = self.env["res.users"].create(
            {"name": "Owner Of The Record", "login": "br_portal_owner"}
        )
        responsible = self.env["res.users"].create(
            {"name": "Responsible For The Work", "login": "br_portal_responsible"}
        )
        stakeholder = self.env["res.partner"].create({"name": "Stakeholder Company"})
        br = self.env["business.requirement"].create(
            {
                "description": "who is assigned",
                "portal_published": True,
                "user_id": owner.id,
                "responsible_user_id": responsible.id,
                "partner_id": stakeholder.id,
            }
        )
        # The deliverable module extends this page with a field the public
        # user cannot read, so browse it as the portal user does
        self.authenticate(self.portal_user.login, self.portal_user.login)
        page = self.url_open(
            f"/my/business_requirement/{br.id}?access_token={br._portal_ensure_token()}"
        )
        self.assertEqual(page.status_code, 200)
        # only our own heading: the thread's default one is hidden
        self.assertNotIn("Communication History", page.text)
        assigned, requested = page.text.split("Assigned to")[1].split("Requested by")
        self.assertIn(responsible.name, assigned)
        self.assertNotIn(owner.name, assigned)
        self.assertIn(stakeholder.name, requested)
