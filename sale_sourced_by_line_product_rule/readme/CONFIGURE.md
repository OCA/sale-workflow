To create warehouse rules, you need the *Sales / Administrator* access right.

1.  Go to *Sales \> Products \> Products* and open a product.
2.  In the *Warehouse Rules* tab, add a line and select its *Warehouse*.
3.  Choose what the rule applies to:
    - a variant: fill in *Product*;
    - the variants having some attribute values: fill in *Attribute Values*;
    - all the variants: leave both fields empty.

When several rules match a variant, a rule on the variant wins over a rule on
attribute values, which wins over a rule on the whole product. With values of
several attributes, a variant has to match one value of each attribute.

The warehouse that results from the rules is displayed on the variant form, in
the *Inventory* tab, as *Default Warehouse*.

A rule belongs to the company in which it is created, and only applies to the
sale orders of this company.
