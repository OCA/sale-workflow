import {
    BadgeSelectionField,
    badgeSelectionField,
} from "@web/views/fields/badge_selection/badge_selection_field";
import {registry} from "@web/core/registry";

// Clicking the selected badge of an optional many2one clears it, as core
// does for a selection field (and for both in later versions)
export class SalePlannerBadgeSelectionField extends BadgeSelectionField {
    onChange(value) {
        const {required} = this.props.record.fields[this.props.name];
        if (this.type === "many2one" && value === this.value && !required) {
            this.props.record.update({[this.props.name]: false});
        } else {
            super.onChange(value);
        }
    }
}

registry.category("fields").add("sale_planner_badge_selection", {
    ...badgeSelectionField,
    component: SalePlannerBadgeSelectionField,
});
