- The flow through the eCommerce checkout shares the code path tested with the
  order portal but has no test of its own, as `website_sale` is not a
  dependency.
- The salesperson cannot yet choose the installments on the quotation in the
  backend.
- Fiscal localizations may need to fold the surcharge into a field of the
  fiscal document instead of a product line.
