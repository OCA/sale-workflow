/* Copyright 2026 Tecnativa - Carlos Dauden
 * License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */
import {SaleOrderLineListRenderer} from "@sale/js/sale_order_line_field/sale_order_line_field";
import {patch} from "@web/core/utils/patch";

patch(SaleOrderLineListRenderer.prototype, {
    getRowClass(record) {
        let classNames = super.getRowClass(record);
        if (
            this.props.hideComposition &&
            this.isComboItem(record) &&
            this.getComboRecord(record)?.data.collapse_composition
        ) {
            classNames += " text-muted o_hide_composition";
        }
        return classNames;
    },

    /**
     * Combo item lines come right after their combo line.
     * @param {Object} record a combo item line
     * @returns {Object|null}
     */
    getComboRecord(record) {
        const records = this.props.list.records;
        for (let index = records.indexOf(record) - 1; index >= 0; index--) {
            if (this.isCombo(records[index])) {
                return records[index];
            }
        }
        return null;
    },
});
