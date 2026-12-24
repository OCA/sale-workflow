This module adds the list action Apply Pricelist on sales orders.

The user selects records and starts the action. If every selected record is a quotation (`draft` or `sent`), a wizard opens. The user selects one pricelist and clicks Confirm. The module writes that pricelist on each selected quotation and recomputes the line prices.

If one selected record is not a quotation, the module raises an error and lists the name of each blocked record. It does not change any record.

The action is on the list Action menu. It is visible on Quotations (`sale.view_quotation_tree`) and on Sales Orders (`sale.view_order_tree`). On Sales Orders the list contains confirmed orders, so the action raises the error.
