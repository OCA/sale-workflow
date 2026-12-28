**The plan.** The option whose interest the company charges (set in *Account
Payment Installments*) uses the *Surcharge Product* of the plan: its income
account receives the interest.

![Installment plan with the surcharge product](../static/description/plan.png)

**Paying the order.** The customer opens the quotation on the portal (or reaches
the payment step of the eCommerce checkout) and picks the number of
installments. With an option charged by the company, the selector shows the
order total plus the interest, and that is what the payer is charged. The order
itself is not changed yet.

![Installment selector on the order portal](../static/description/selector.png)

When the payment is authorized or done, the surcharge line is added to the
order and the order is confirmed: its total is what was paid.

![Order paid on the portal](../static/description/order_paid_portal.png)

![Sales order with the surcharge line](../static/description/order_surcharge.png)

An abandoned or refused payment leaves the order as it was, and a new attempt
starts from the same total. With any other option, the order is left alone.

The options charged by the company are only offered when the whole order is
being paid and has no payment yet. A down payment or a partial payment keeps the
other options. A copied order does not copy the surcharge line.
