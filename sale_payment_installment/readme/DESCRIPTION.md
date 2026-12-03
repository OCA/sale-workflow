An installment plan can charge interest in two ways. The payment provider (or
the card issuer) can charge it on top of what the customer owes, and the sales
order is not concerned. Or the company itself can charge it, as the price of
selling in installments: then the interest is revenue of the company and has to
be on the sales order and on the invoice.

This module handles the second case. When the customer pays a whole sales order
and picks an option whose interest is charged by the company, the transaction
is created for the order total plus the interest. The order is only changed
once the payment is confirmed: a surcharge line is added, so that its total
matches what was paid, and then the order is confirmed. An abandoned or refused
payment leaves the order as it was.

The line uses the surcharge product of the installment plan: its income account
is where the interest is posted. When the product has taxes, the price of the
line is set so that the total grows by the interest shown to the payer.
