// Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
// License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import configuratorTourUtils from "@sale/js/tours/product_configurator_tour_utils";

export const UOM_CHOICE = ".o_sale_product_configurator_uom_choice";

/**
 * Wait for the unit choices of the sofa to be exactly ``uoms``, with
 * ``selected`` selected.
 *
 * @param {String[]} uoms - The units offered, in order.
 * @param {String} selected - The selected unit.
 * @returns {Object} The tour step.
 */
export function assertUoms(uoms, selected) {
    const offered = uoms
        .map((uom) => `:has(${UOM_CHOICE}:contains("${uom}"))`)
        .join("");
    return {
        content: `Assert that ${uoms.join(", ")} are offered, ${selected} selected`,
        trigger: `
            ${configuratorTourUtils.productSelector("Sofa")}${offered}
            ${UOM_CHOICE}.active:contains("${selected}")
        `,
        run() {
            const choices = [...document.querySelectorAll(UOM_CHOICE)].map((li) =>
                li.innerText.trim()
            );
            if (JSON.stringify(choices) !== JSON.stringify(uoms)) {
                throw new Error(`Expected units ${uoms}, got ${choices}`);
            }
        },
    };
}

export function selectColor(color) {
    return configuratorTourUtils.selectAttribute("Sofa", "Color", color);
}
