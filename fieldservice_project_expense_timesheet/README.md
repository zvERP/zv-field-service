# Field Service Project Expense Timesheet

Adds two smart buttons to field service orders (`fsm.order`) that are linked to a
project:

- **Expenses** (`project_expense_count`): number of expenses (`hr.expense`)
  charged to the analytic account of the order's project.
- **Hours** (`project_task_hours`): time spent (`effective_hours`) on the
  order's project task.

Each button opens the form to create a new record, prefilled with the order
name, the project and task (timesheets) or the project analytic account at 100%
(expenses).

## Odoo 18 notes

- The analytic account of a project moved from
  `project.project.analytic_account_id` to `project.project.account_id`, and
  `project.task` no longer has an analytic account of its own. The field
  `fsm.order.project_analytic_account_id` is therefore now related to
  `project_id.account_id`.
- The expense count is still a single SQL aggregate over
  `hr.expense.analytic_distribution`, rewritten with the new
  `odoo.tools.SQL` / `Query` API (`Query.select()` returns an `SQL` object in
  18, and the `GROUP BY` clause is set on the query with `Query.groupby`).
