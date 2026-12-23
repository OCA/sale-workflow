1.  Create a sales order with storable products and the configured service.
2.  Confirm it: the task is created and the order gets the delivery block reason of the
    service. Nothing else is generated.
3.  Close the task: the block is released and the procurements are run.

All the tasks of the order in the project of the service are considered, including those
added by the users. The tasks of the other orders in the same project are not. The check is
also done when a task is archived, deleted, or moved to another project or sales order.

The delivery block reason of the customer or of the payment terms has the priority and it is
not released by the tasks. When it is removed and there are still open tasks, it is replaced
by the reason of the service.

The users of the group 'Release Delivery Block in Sales Orders' can release the order without
waiting for the tasks.

If the procurements can not be run when the tasks are closed, for example because a product
has no vendor, the order stays blocked and the salesperson gets an activity with the error.
After solving the problem, use 'Release Delivery Block'.

The operations are planned starting from the release of the block, if they would be planned
earlier according to the order date. Their deadline does not change.
