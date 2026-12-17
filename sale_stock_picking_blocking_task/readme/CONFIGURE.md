1.  Go to 'Sales \> Configuration \> Sales Orders \> Delivery Block Reason' and create a
    reason, for example 'Artwork to approve'. Do not use the same reason for customers or
    payment terms: the tasks would release those blocks too.
2.  Open a service that creates a task on order ('Task' or 'Project & Task') and set the
    'Default Delivery Block Reason'.

The tasks have to be closed, which means in the 'Done' or 'Cancelled' state. Since Odoo 17
the state does not depend on the stage: moving a task to another stage, even if folded in the
kanban view, does not close it. The module `project_task_stage_state` (OCA/project) can set
the state according to the stage.

The setting 'Lock Confirmed Sales' can not be used, because the locked orders do not
generate procurements.
