/* License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl). */
import {registry} from "@web/core/registry";

const value = (name) => `.o_search_panel_category_value:contains("${name}")`;

registry.category("web_tour.tours").add("sale_product_catalog_extended_categories", {
    steps: () => [
        {
            content: "Open the product catalog",
            trigger: 'button[name="action_add_from_catalog"]',
            run: "click",
        },
        {trigger: value("Catalog Chairs")},
        {trigger: value("Catalog Tables")},
        {
            content: "Only show the products of the last sales",
            trigger: `${value("Last sales")} header`,
            run: "click",
        },
        {
            content: "The categories without last sales are gone",
            trigger: `.o_search_panel:not(:has(${value("Catalog Tables")}))`,
        },
        {trigger: value("Catalog Chairs")},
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
