Ships and invoices routine orders of regular customers without anyone
clicking.

Customers marked *Auto-ship orders* get auto-ship sales orders. When such an
order is confirmed in a warehouse that allows auto-ship, its delivery is marked
*Auto-ship*. An hourly scheduled action reserves these deliveries, like the
*Check Availability* button, and validates the ones where every product is
fully reserved. Deliveries waiting for stock are retried at the next run.

In the same run, auto-ship orders whose deliveries are all done (by the
system or by hand) and still marked *Auto-ship* are invoiced, exactly like
*Create Invoice* (regular invoice) then *Confirm*. If invoicing fails, the
order gets a note and a to-do for the salesperson, and it is not retried.

The warehouse stays in control: it chooses which warehouses ship
automatically and can untick *Auto-ship* on any delivery to handle it by hand.
Everything the automation does, and every time someone turns it off or on, is
written as an internal note in the order and delivery history. Customers
receive no extra emails.

Out of scope: partial deliveries (the module never creates a backorder),
multi-step deliveries, products tracked by lot or serial number, down
payments, sending invoices by email, payments, multi-company.
