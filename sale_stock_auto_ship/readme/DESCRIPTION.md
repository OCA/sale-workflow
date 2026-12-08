Ships routine orders of regular customers without anyone clicking
Validate.

Customers marked *Auto-ship orders* get auto-ship sales orders. When such an
order is confirmed in a warehouse that allows auto-ship, its delivery is marked
*Auto-ship*. An hourly scheduled action reserves these deliveries, like the
*Check Availability* button, and validates the ones where every product is
fully reserved. Deliveries waiting for stock are retried at the next run.

The warehouse stays in control: it chooses which warehouses ship
automatically and can untick *Auto-ship* on any delivery to handle it by hand.
Everything the automation does, and every time someone turns it off or on, is
written as an internal note in the order and delivery history. Customers
receive no extra emails.

Out of scope: partial deliveries (the module never creates a backorder),
multi-step deliveries, products tracked by lot or serial number.
