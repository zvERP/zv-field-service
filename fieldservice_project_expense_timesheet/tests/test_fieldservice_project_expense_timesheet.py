from odoo.tests.common import TransactionCase


class TestFsmOrderProjectExpenseTimesheet(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.groups_id |= cls.env.ref("hr_expense.group_hr_expense_manager")
        cls.partner = cls.env["res.partner"].create({"name": "Partner test"})
        cls.location = cls.env["fsm.location"].create(
            {"name": "Location test", "owner_id": cls.partner.id}
        )
        cls.plan = cls.env["account.analytic.plan"].create({"name": "Plan test"})
        cls.analytic_account = cls.env["account.analytic.account"].create(
            {"name": "Analytic account test", "plan_id": cls.plan.id}
        )
        cls.other_analytic_account = cls.env["account.analytic.account"].create(
            {"name": "Other analytic account test", "plan_id": cls.plan.id}
        )
        cls.project = cls.env["project.project"].create(
            {
                "name": "Project test",
                "account_id": cls.analytic_account.id,
                "allow_timesheets": True,
            }
        )
        cls.task = cls.env["project.task"].create(
            {"name": "Task test", "project_id": cls.project.id}
        )
        cls.employee = cls.env["hr.employee"].create({"name": "Employee test"})
        cls.expense_product = cls.env.ref("hr_expense.expense_product_meal")
        cls.order = cls.env["fsm.order"].create(
            {
                "location_id": cls.location.id,
                "project_id": cls.project.id,
                "project_task_id": cls.task.id,
            }
        )

    def _create_expense(self, analytic_account):
        return self.env["hr.expense"].create(
            {
                "name": "Expense test",
                "employee_id": self.employee.id,
                "product_id": self.expense_product.id,
                "total_amount_currency": 100.0,
                "analytic_distribution": {str(analytic_account.id): 100},
            }
        )

    def test_order_form_smart_buttons(self):
        form_view = self.env.ref("fieldservice.fsm_order_form")
        arch = self.env["ir.ui.view"].get_view(form_view.id, "form")["arch"]
        self.assertIn("action_add_project_expense", arch)
        self.assertIn("action_add_project_task_timesheet", arch)
        self.assertIn("project_expense_count", arch)
        self.assertIn("project_task_hours", arch)

    def test_project_analytic_account_id(self):
        self.assertEqual(self.order.project_analytic_account_id, self.analytic_account)

    def test_expense_count(self):
        self.assertEqual(self.order.project_expense_count, 0)
        self._create_expense(self.analytic_account)
        self._create_expense(self.analytic_account)
        self._create_expense(self.other_analytic_account)
        self.order.invalidate_recordset(["project_expense_count"])
        self.assertEqual(self.order.project_expense_count, 2)

    def test_expense_count_without_analytic_account(self):
        order = self.env["fsm.order"].create({"location_id": self.location.id})
        self.assertFalse(order.project_analytic_account_id)
        self.assertEqual(order.project_expense_count, 0)
        self.assertEqual(order.project_task_hours, 0.0)

    def test_project_task_hours(self):
        self.assertEqual(self.order.project_task_hours, 0.0)
        self.env["account.analytic.line"].create(
            {
                "name": "Timesheet test",
                "project_id": self.project.id,
                "task_id": self.task.id,
                "employee_id": self.employee.id,
                "unit_amount": 2.5,
            }
        )
        self.order.invalidate_recordset(["project_task_hours"])
        self.assertEqual(self.order.project_task_hours, 2.5)

    def test_action_add_project_expense(self):
        action = self.order.action_add_project_expense()
        self.assertEqual(action["res_model"], "hr.expense")
        self.assertFalse(action["res_id"])
        self.assertEqual(
            action["views"],
            [(self.env.ref("hr_expense.hr_expense_view_form").id, "form")],
        )
        self.assertEqual(action["context"]["default_name"], self.order.name)
        self.assertEqual(
            action["context"]["default_analytic_distribution"],
            {str(self.analytic_account.id): 100},
        )

    def test_action_add_project_expense_without_analytic_account(self):
        order = self.env["fsm.order"].create({"location_id": self.location.id})
        action = order.action_add_project_expense()
        self.assertNotIn("default_analytic_distribution", action["context"])

    def test_action_add_project_task_timesheet(self):
        action = self.order.action_add_project_task_timesheet()
        self.assertEqual(action["res_model"], "account.analytic.line")
        self.assertEqual(action["context"]["default_project_id"], self.project.id)
        self.assertEqual(action["context"]["default_task_id"], self.task.id)
        self.assertEqual(action["context"]["default_name"], self.order.name)

    def test_action_add_project_task_timesheet_without_task(self):
        order = self.env["fsm.order"].create({"location_id": self.location.id})
        self.assertFalse(order.action_add_project_task_timesheet())
