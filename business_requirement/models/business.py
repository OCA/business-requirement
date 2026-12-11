# Copyright 2017 Elico Corp (https://www.elico-corp.com).
# Copyright 2019 Tecnativa - Alexandre Díaz
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class BusinessRequirement(models.Model):
    _inherit = ["mail.thread", "mail.activity.mixin", "portal.mixin"]
    _name = "business.requirement"
    _description = "Business Requirement"
    _order = "name desc"
    _rec_names_search = ["name", "description"]

    sequence = fields.Char(readonly=True, copy=False, index=True)
    name = fields.Char(copy=False)
    description = fields.Char(required=True)
    business_requirement = fields.Html(string="Customer Story")
    scenario = fields.Html()
    gap = fields.Html()
    test_case = fields.Html()
    terms_and_conditions = fields.Html()
    category_ids = fields.Many2many(
        comodel_name="business.requirement.category",
        string="Categories",
        relation="business_requirement_category_rel",
    )
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("confirmed", "Confirmed"),
            ("approved", "Approved"),
            ("in_progress", "In progress"),
            ("done", "Done"),
            ("cancel", "Cancel"),
            ("drop", "Drop"),
        ],
        default="draft",
        copy=False,
        group_expand=True,
        tracking=True,
    )
    change_request = fields.Boolean(string="Change Request?")
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Stakeholder",
        copy=False,
    )
    priority = fields.Selection(
        selection=[("0", "Low"), ("1", "Normal"), ("2", "High")],
        required=True,
        default="1",
    )
    requested_user_id = fields.Many2one(
        comodel_name="res.users",
        string="Requested by",
        required=True,
        default=lambda self: self.env.user,
    )
    confirmation_date = fields.Datetime(copy=False, readonly=True)
    confirmed_user_id = fields.Many2one(
        comodel_name="res.users", string="Confirmed by", copy=False, readonly=True
    )
    responsible_user_id = fields.Many2one(
        comodel_name="res.users",
        string="Responsible",
        copy=False,
        default=lambda self: self.env.user,
    )
    reviewer_ids = fields.Many2many(
        comodel_name="res.users",
        string="Reviewers",
        copy=False,
    )
    approval_date = fields.Datetime(copy=False, readonly=True)
    approved_id = fields.Many2one(
        comodel_name="res.users", string="Approved by", copy=False, readonly=True
    )
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
    )
    to_be_reviewed = fields.Boolean()
    kanban_state = fields.Selection(
        selection=[
            ("normal", "In Progress"),
            ("on_hold", "On Hold"),
            ("done", "Ready for next stage"),
        ],
        tracking=True,
        default="normal",
    )
    origin = fields.Char(string="Source")
    portal_published = fields.Boolean("In Portal", default=False)
    user_id = fields.Many2one(
        comodel_name="res.users",
        string="Owner",
        default=lambda self: self.env.user,
        required=True,
        tracking=True,
    )
    date = fields.Date(
        default=lambda self: self.env.context.get(
            "date", fields.Date.context_today(self)
        ),
        required=True,
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "/") == "/":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "business.requirement"
                )
        records = super().create(vals_list)
        default_owner = self.env.context.get("default_user_id")
        for br, vals in zip(records, vals_list, strict=True):
            br._notify_new_reviewers(
                owner_notified=bool(vals.get("user_id", default_owner))
            )
        return records

    def write(self, vals):
        if vals.get("state"):
            user = self.env.user
            user_manager = user.has_group(
                "business_requirement.group_business_requirement_manager"
            )
            date = fields.Datetime.now()
            if vals["state"] == "confirmed":
                vals.update({"confirmed_user_id": user.id, "confirmation_date": date})
            if vals["state"] == "draft":
                vals.update(
                    {
                        "confirmed_user_id": False,
                        "approved_id": False,
                        "confirmation_date": False,
                        "approval_date": False,
                    }
                )
            if vals["state"] == "approved":
                if user_manager:
                    vals.update({"approved_id": user.id, "approval_date": date})
                else:
                    raise ValidationError(
                        _(
                            "You can only move to the following stage: "
                            "draft/confirmed /cancel/drop."
                        )
                    )
            if vals["state"] in {"approved", "in_progress", "done"}:
                if not user_manager:
                    raise ValidationError(
                        _(
                            "You can only move to the following stage: "
                            "draft/confirmed/cancel/drop."
                        )
                    )
        old_reviewers = {}
        if "reviewer_ids" in vals:
            old_reviewers = {br.id: br.reviewer_ids for br in self}
        res = super().write(vals)
        if old_reviewers:
            self._notify_new_reviewers(
                old_reviewers, owner_notified=bool(vals.get("user_id"))
            )
        return res

    @api.depends("name", "description")
    def _compute_display_name(self):
        """Display [Name] Description"""
        for br in self:
            br.display_name = f"[{br.name}] {br.description}"

    @api.returns("mail.message", lambda value: value.id)
    def message_post(self, **kwargs):
        context = self.env.context
        if context.get("default_model") == "business.requirement" and context.get(
            "default_res_id"
        ):
            br_rec = self.env[context["default_model"]].browse(
                context["default_res_id"]
            )
            kwargs["subject"] = f"Re: {br_rec.name}-{br_rec.description}"
        return super(
            BusinessRequirement, self.with_context(mail_create_nosubscribe=True)
        ).message_post(**kwargs)

    def get_portal_confirmation_action(self):
        return (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param(
                "business_requirement.br_portal_confirmation_options", default="none"
            )
        )

    def _compute_access_url(self):
        res = super()._compute_access_url()
        for br in self:
            br.access_url = f"/my/business_requirement/{br.id}"
        return res

    def portal_publish_button(self):
        self.ensure_one()
        return self.write({"portal_published": not self.portal_published})

    def _message_auto_subscribe_followers(self, updated_values, default_subtype_ids):
        """Subscribe the reviewers, as mail.thread does for the owner. Like
        project.task with user_ids, they are notified apart, from create and
        write, which know the reviewers there were before."""
        res = super()._message_auto_subscribe_followers(
            updated_values, default_subtype_ids
        )
        if updated_values.get("reviewer_ids"):
            reviewer_ids = self._fields["reviewer_ids"].convert_to_cache(
                updated_values["reviewer_ids"], self.browse(), validate=False
            )
            # Leave out users created by the command itself (NewId)
            reviewers = self.env["res.users"].browse(
                [rid for rid in reviewer_ids if isinstance(rid, int)]
            )
            res += [
                (partner.id, default_subtype_ids, False)
                for partner in reviewers.sudo().partner_id
            ]
        return res

    def _notify_new_reviewers(self, old_reviewers=None, owner_notified=False):
        """Notify the reviewers added to each requirement, as mail.thread does
        for the owner (user_id). Nobody is notified of adding themselves.

        :param old_reviewers: dict {requirement id: res.users} holding the
            reviewers before the change; none when the requirement is created
        :param owner_notified: whether the operation set the owner, who then
            got the standard "You have been assigned" notification and does
            not need a second one as a reviewer
        """
        if self.env.context.get("tracking_disable"):
            return
        old_reviewers = old_reviewers or {}
        no_user = self.env["res.users"]
        for br in self:
            new_reviewers = br.reviewer_ids - old_reviewers.get(br.id, no_user)
            new_reviewers -= self.env.user
            if owner_notified:
                new_reviewers -= br.user_id
            br._notify_reviewer_assigned(new_reviewers)

    def _notify_reviewer_assigned(self, reviewers):
        """Send each reviewer, in their own language, the notification that
        they have been added as a reviewer of this requirement."""
        self.ensure_one()
        # Same conditions as mail.thread for the owner's notification
        if (
            not reviewers
            or self.env.context.get("mail_auto_subscribe_no_notify")
            or not self.env.registry.ready
        ):
            return
        for reviewer in reviewers:
            br = self.with_context(lang=reviewer.lang)
            model_description = br.env["ir.model"]._get(br._name).display_name
            body = br.env["ir.qweb"]._render(
                "business_requirement.message_reviewer_assigned",
                {
                    "object": br,
                    "reviewer_name": reviewer.name,
                    "model_description": model_description,
                },
                minimal_qcontext=True,
            )
            br.message_notify(
                subject=br.env._(
                    "You have been added as a reviewer of %s", br.display_name
                ),
                body=body,
                partner_ids=reviewer.partner_id.ids,
                record_name=br.display_name,
                email_layout_xmlid="mail.mail_notification_layout",
                model_description=model_description,
            )


class BusinessRequirementCategory(models.Model):
    _name = "business.requirement.category"
    _description = "Categories"

    name = fields.Char(required=True)
    parent_id = fields.Many2one(
        comodel_name="business.requirement.category",
        string="Parent Category",
        ondelete="restrict",
    )
