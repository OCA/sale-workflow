/* Copyright 2025 ForgeFlow S.L.
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl). */

import {SaleOrderLineProductField} from "@sale/js/sale_product_field";
import {patch} from "@web/core/utils/patch";

patch(SaleOrderLineProductField.prototype, {
    get label() {
        const name = this.props.record.data.name || "";
        const productName =
            this.translatedProductName ||
            this.props.record.data.product_id?.display_name ||
            "";
        const lines = name
            .split("\n")
            .filter((line) => !/Custom:\s*$/.test(line))
            .map((line) => line.replace(/:\s*Custom:\s*/, ": "));
        while (
            lines.length > 1 &&
            productName &&
            lines[0] === productName &&
            lines[1].startsWith(productName)
        ) {
            lines.shift();
        }
        return lines.join("\n");
    },
    updateLabel(value) {
        this.props.record.update({
            name:
                value ||
                this.translatedProductName ||
                this.props.record.data.product_id?.display_name ||
                "",
        });
    },
});
