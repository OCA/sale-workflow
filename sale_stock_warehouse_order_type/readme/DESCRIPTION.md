This module extends sale_stock_partner_warehouse to control its
interaction with sale_order_type. The warehouse of a quotation with a type
is taken from the first of these that has one:

1.  The shipping address, if "Prioritize Shipping Partner in Sale Warehouse
    Proposal" is enabled in the sales settings.
2.  The customer.
3.  The salesperson.
4.  The sale order type.
