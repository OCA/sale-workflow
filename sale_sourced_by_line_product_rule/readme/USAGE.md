1.  Create a sale order and add a product that has a warehouse rule: the
    warehouse of the line is the one of the rule. Without a matching rule, it
    is the warehouse of the sale order.
2.  If needed, change the warehouse on the line: it is kept, even if the
    warehouse of the sale order changes afterwards.
3.  If all the goods are sent from a single warehouse, different from the sale
    order one, a warning is displayed: the warehouse of the sale order is
    changed on confirmation.
