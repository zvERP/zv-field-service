from odoo import api, fields, models
from odoo.tools import SQL


class FSMOrder(models.Model):
    _inherit = "fsm.order"

    project_analytic_account_id = fields.Many2one(
        "account.analytic.account",
        string="Project Analytic Account",
        related="project_id.account_id",
        readonly=True,
    )
    project_expense_count = fields.Integer(
        string="Expenses",
        compute="_compute_project_costs_and_hours",
    )
    project_task_hours = fields.Float(
        string="Hours",
        compute="_compute_project_costs_and_hours",
    )

    @api.depends("project_analytic_account_id", "project_task_id.effective_hours")
    def _compute_project_costs_and_hours(self):
        analytic_ids = {
            order.project_analytic_account_id.id
            for order in self
            if order.project_analytic_account_id
        }
        expense_count_per_analytic = {}

        if analytic_ids:
            expense_query = self.env["hr.expense"]._search([])
            expense_query.add_where(SQL("hr_expense.analytic_distribution IS NOT NULL"))
            expense_query.add_where(
                SQL(
                    "hr_expense.analytic_distribution ?| %s",
                    [str(analytic_id) for analytic_id in analytic_ids],
                )
            )
            expense_query.order = None
            expense_query.groupby = SQL(
                "jsonb_object_keys(hr_expense.analytic_distribution)"
            )
            query = expense_query.select(
                SQL(
                    "jsonb_object_keys(hr_expense.analytic_distribution)"
                    " AS analytic_account_id"
                ),
                SQL("COUNT(hr_expense.id) AS expense_count"),
            )
            self.env.cr.execute(query)
            expense_count_per_analytic = {
                int(record["analytic_account_id"]): record["expense_count"]
                for record in self.env.cr.dictfetchall()
            }

        for order in self:
            order.project_expense_count = expense_count_per_analytic.get(
                order.project_analytic_account_id.id,
                0,
            )
            order.project_task_hours = (
                order.project_task_id.effective_hours if order.project_task_id else 0.0
            )

    def action_add_project_expense(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id(
            "hr_expense.hr_expense_actions_my_all"
        )
        action["view_mode"] = "form"
        action["views"] = [(self.env.ref("hr_expense.hr_expense_view_form").id, "form")]
        action["res_id"] = False
        action["domain"] = []
        action_context = dict(self.env.context)
        if self.project_analytic_account_id:
            action_context["default_analytic_distribution"] = {
                str(self.project_analytic_account_id.id): 100,
            }
        action_context.update(
            {
                "default_name": self.name,
                "form_view_initial_mode": "edit",
                "search_default_my_expenses": 0,
            }
        )
        action["context"] = action_context
        return action

    def action_add_project_task_timesheet(self):
        self.ensure_one()
        task = self.project_task_id
        if not task:
            return False

        return {
            "name": "New Timesheet",
            "type": "ir.actions.act_window",
            "res_model": "account.analytic.line",
            "view_mode": "form",
            "views": [
                (self.env.ref("hr_timesheet.timesheet_view_form_user").id, "form")
            ],
            "target": "current",
            "context": {
                **self.env.context,
                "is_timesheet": 1,
                "form_view_initial_mode": "edit",
                "default_name": self.name,
                "default_project_id": task.project_id.id,
                "default_task_id": task.id,
            },
        }
