# Copyright 2026 Binhex
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo import Command
from odoo.tests import TransactionCase, new_test_user, tagged


# post_install: mail.thread sends no assignment notification while the
# registry is still loading, which is when at_install tests run.
@tagged("post_install", "-at_install")
class TestReviewerNotification(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, mail_create_nolog=True))
        # New users take the default language of the database, and English may
        # not even be active there: set it, as the texts checked are in English
        cls.env["res.lang"]._activate_lang("en_US")
        cls.manager = new_test_user(
            cls.env,
            login="br_manager",
            name="Requirement Manager",
            groups="business_requirement.group_business_requirement_manager",
            lang="en_US",
        )
        cls.reviewer_1 = new_test_user(
            cls.env,
            login="br_reviewer_1",
            name="First Reviewer",
            groups="business_requirement.group_business_requirement_user",
            lang="en_US",
        )
        cls.reviewer_2 = new_test_user(
            cls.env,
            login="br_reviewer_2",
            name="Second Reviewer",
            groups="business_requirement.group_business_requirement_user",
            lang="en_US",
        )
        cls.BR = cls.env["business.requirement"].with_user(cls.manager)

    def _assignment_notifications(self, br, user):
        return self.env["mail.message"].search(
            [
                ("model", "=", br._name),
                ("res_id", "=", br.id),
                ("message_type", "=", "user_notification"),
                ("partner_ids", "in", user.partner_id.ids),
            ]
        )

    def test_create_notifies_reviewers(self):
        br = self.BR.create(
            {"description": "test", "reviewer_ids": [Command.set(self.reviewer_1.ids)]}
        )
        self.assertIn(self.reviewer_1.partner_id, br.message_partner_ids)
        notification = self._assignment_notifications(br, self.reviewer_1)
        self.assertEqual(len(notification), 1)
        self.assertEqual(
            notification.subject,
            f"You have been added as a reviewer of {br.display_name}",
        )
        # Addressed to the reviewer, not to the owner of the requirement
        self.assertIn("Dear First Reviewer,", notification.body)
        self.assertNotIn(self.manager.name, notification.body)

    def test_write_notifies_only_added_reviewers(self):
        br = self.BR.create(
            {"description": "test", "reviewer_ids": [Command.set(self.reviewer_1.ids)]}
        )
        br.write({"reviewer_ids": [Command.link(self.reviewer_2.id)]})
        self.assertIn(self.reviewer_2.partner_id, br.message_partner_ids)
        self.assertEqual(len(self._assignment_notifications(br, self.reviewer_1)), 1)
        notification = self._assignment_notifications(br, self.reviewer_2)
        self.assertEqual(len(notification), 1)
        self.assertIn("Dear Second Reviewer,", notification.body)
        # Writing the same reviewers again, or removing one, notifies nobody
        reviewers = self.reviewer_1 | self.reviewer_2
        br.write({"reviewer_ids": [Command.set(reviewers.ids)]})
        br.write({"reviewer_ids": [Command.unlink(self.reviewer_2.id)]})
        self.assertEqual(len(self._assignment_notifications(br, self.reviewer_1)), 1)
        self.assertEqual(len(self._assignment_notifications(br, self.reviewer_2)), 1)

    def test_notification_in_reviewer_language(self):
        self.env["res.lang"]._activate_lang("es_ES")
        self.reviewer_2.lang = "es_ES"
        # Spanish texts set here, so that the test does not depend on the
        # translations of the module
        self.env["ir.model"]._get("business.requirement").with_context(
            lang="es_ES"
        ).name = "Requisito de negocio"
        self.env.ref(
            "business_requirement.message_reviewer_assigned"
        ).update_field_translations(
            "arch_db",
            {
                "es_ES": {
                    "You have been added as a reviewer of the": (
                        "Se le ha añadido como revisor del"
                    )
                }
            },
        )
        br = self.BR.create(
            {
                "description": "test",
                "reviewer_ids": [Command.set((self.reviewer_1 | self.reviewer_2).ids)],
            }
        )
        body_1 = self._assignment_notifications(br, self.reviewer_1).body
        body_2 = self._assignment_notifications(br, self.reviewer_2).body
        self.assertIn("reviewer of the Business Requirement", body_1)
        self.assertIn("revisor del Requisito de negocio", body_2)

    def test_owner_and_reviewer_notified_once(self):
        """A user set as owner and reviewer at once only gets the standard
        owner notification"""
        br = self.BR.create(
            {
                "description": "test",
                "user_id": self.reviewer_1.id,
                "reviewer_ids": [Command.set(self.reviewer_1.ids)],
            }
        )
        notification = self._assignment_notifications(br, self.reviewer_1)
        self.assertEqual(len(notification), 1)
        self.assertEqual(
            notification.subject, f"You have been assigned to {br.display_name}"
        )
        br.write(
            {
                "user_id": self.reviewer_2.id,
                "reviewer_ids": [Command.link(self.reviewer_2.id)],
            }
        )
        self.assertIn(self.reviewer_2.partner_id, br.message_partner_ids)
        self.assertEqual(len(self._assignment_notifications(br, self.reviewer_2)), 1)

    def test_self_assignment_is_not_notified(self):
        br = self.BR.with_user(self.reviewer_1).create({"description": "test"})
        self.assertNotIn(self.manager.partner_id, br.message_partner_ids)
        br.with_user(self.manager).write(
            {"reviewer_ids": [Command.link(self.manager.id)]}
        )
        self.assertIn(self.manager.partner_id, br.message_partner_ids)
        self.assertFalse(self._assignment_notifications(br, self.manager))

    def test_tracking_disable(self):
        br = self.BR.with_context(tracking_disable=True).create(
            {"description": "test", "reviewer_ids": [Command.set(self.reviewer_1.ids)]}
        )
        self.assertNotIn(self.reviewer_1.partner_id, br.message_partner_ids)
        self.assertFalse(self._assignment_notifications(br, self.reviewer_1))
