/* License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl). */
import {registry} from "@web/core/registry";

const card = (name) => `.o_kanban_record:contains("${name}")`;
const amounts = (section, total) => [
    {
        trigger: `.o_section_row:contains("Section") .o_section_subtotal:contains("${section}")`,
    },
    {trigger: `.o_search_panel_sections div:contains("Total"):contains("${total}")`},
];
const closed = {trigger: "body:not(:has(.modal))"};

registry.category("web_tour.tours").add("sale_product_catalog_extended_amounts", {
    steps: () => [
        {
            content: "Open the product catalog",
            trigger: 'button[name="action_add_from_catalog"]',
            run: "click",
        },
        ...amounts("20.00", "30.00"),
        {
            content: "Add a line in the pop-up",
            trigger: `${card("Catalog Product C")} button:contains("Add")`,
            run: "click",
        },
        {
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        closed,
        ...amounts("60.00", "70.00"),
        {
            content: "Change the quantity on the card",
            trigger: `${card("Catalog Product C")} button[aria-label="Increase quantity"]`,
            run: "click",
        },
        ...amounts("100.00", "110.00"),
        {
            content: "Change the quantity in the pop-up",
            trigger: `${card("Catalog Product C")} button:contains("Edit")`,
            run: "click",
        },
        {
            trigger: '.modal [name="product_uom_qty"] input',
            run: "edit 3",
        },
        {
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        closed,
        ...amounts("140.00", "150.00"),
        {
            content: "Add a second line of the same product",
            trigger: `${card("Catalog Product C")} button:contains("New line")`,
            run: "click",
        },
        {
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        closed,
        ...amounts("180.00", "190.00"),
        {
            content: "Change the quantity on the card of one of the lines",
            trigger: `${card("Catalog Product C")}:has(input:value("3")) button[aria-label="Increase quantity"]`,
            run: "click",
        },
        ...amounts("220.00", "230.00"),
        {
            content: "Back to the quotation",
            trigger: ".o-kanban-button-back",
            run: "click",
        },
        {
            trigger: ".o_form_view .o_field_widget[name=order_line]",
        },
    ],
});
