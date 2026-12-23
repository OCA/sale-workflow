By default, a confirmed sale order with zero-amount lines that have quantities
pending to invoice is shown as *To Invoice*.

This module sets the invoice status of the lines pending to invoice with a zero
total amount to *Nothing to Invoice*, so an order with only such lines is also
*Nothing to Invoice*.

Lines with a zero price but a non-zero total (for example, because of a
fixed-amount tax) keep the *To Invoice* status. The zero-amount lines are still
included in the invoice when the order is invoiced because of other lines.
