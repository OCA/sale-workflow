1.  Create a quotation for an auto-ship customer: *Auto-ship* is ticked. It
    can be changed until the order is confirmed.
2.  Confirm it. The delivery is marked *Auto-ship* and a note on the order
    says it will be validated automatically. If the warehouse doesn't allow
    auto-ship, the note says the delivery will be handled by hand.
3.  The delivery shows a banner while it waits. Each run of the *Auto-ship*
    scheduled action reserves stock and validates the delivery once every
    product is fully reserved, then posts a note on the order and the
    delivery.
4.  Once all its deliveries are done, the same run invoices the order and
    confirms the invoice. For products invoiced on delivered quantities,
    the invoice matches what was shipped. This also applies when the
    warehouse validated the delivery by hand.
5.  To hold a delivery (damaged stock, customer asking to wait, combining
    shipments), untick *Auto-ship* on it. The order gets a note, the
    delivery is left alone and the order is not invoiced automatically.
    Tick it again to resume.
6.  Turning *Allow auto-ship* off on a warehouse pauses all its auto-ship
    deliveries; turning it back on resumes them.
7.  In *Inventory \> Operations \> Transfers*, use the *Auto-ship* filter or
    show the optional *Auto-ship* column.
8.  If automatic invoicing fails, the order gets a note with the error and
    the salesperson a to-do. Invoice it by hand; it is not retried. The
    *Auto-invoicing Failed* filter on sales orders lists those still to
    invoice.

Everything manual keeps working as usual: editing, *Check Availability*,
validating fully or partly, and cancelling. A backorder keeps the *Auto-ship*
choice of the delivery it came from; returns are never auto-ship.

If a delivery can't be validated automatically, its form shows a warning
with the reason and the order gets a note, once per distinct problem. The
delivery is retried at every run; untick *Auto-ship* to handle it by hand.
