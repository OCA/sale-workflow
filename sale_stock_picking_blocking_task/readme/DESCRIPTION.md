This module extends `sale_stock_picking_blocking` to keep a confirmed sales order
blocked until the work of some of its services is done.

It is useful when nothing has to start before an approval: for example, the production of
customized garments that must wait for the customer to approve the artwork, which is a
service sold with the order.

As long as there are open tasks, the order generates no procurement: no delivery, no
manufacturing order and no purchase. When all the tasks are closed the block is released
automatically, as if the order was confirmed at that moment.
