// Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
// License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import configuratorTourUtils from "@sale/js/tours/product_configurator_tour_utils";
import {registry} from "@web/core/registry";
import {stepUtils} from "@web_tour/tour_utils";
import tourUtils from "@sale/js/tours/tour_utils";
import {UOM_CHOICE, assertUoms, selectColor} from "./tour_utils.esm";

registry.category("web_tour.tours").add("sale_product_packaging_variant", {
    steps: () => [
        ...tourUtils.addProduct("Sofa"),
        assertUoms(["Units", "Dozens"], "Units"),
        configuratorTourUtils.setProductUoM("Sofa", "Dozens"),
        configuratorTourUtils.assertProductPrice("Sofa", "120.00"),
        selectColor("green"),
        assertUoms(["Units", "Pack of 6"], "Units"),
        configuratorTourUtils.assertProductPrice("Sofa", "10.00"),
        selectColor("blue"),
        {
            content: "The blue sofa has no packaging: no unit choice",
            trigger: `
                ${configuratorTourUtils.productSelector("Sofa")}:contains("blue"):not(:has(${UOM_CHOICE}))
            `,
        },
        selectColor("green"),
        assertUoms(["Units", "Pack of 6"], "Units"),
        configuratorTourUtils.setProductUoM("Sofa", "Pack of 6"),
        configuratorTourUtils.assertProductPrice("Sofa", "60.00"),
        ...configuratorTourUtils.saveConfigurator(),
        ...stepUtils.saveForm(),
    ],
});
