# Copyright 2026 OBS Solutions
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade
from psycopg2.extensions import AsIs

# Databases that installed an early 19.0 version of this module still store
# the legacy "1"/"0" restriction values, converted to "blocking"/"warning" on
# 18.0 by migrations/18.0.2.0.0. Convert them before the ORM loads the new
# selection, otherwise recomputing an inherited mode raises a ValueError.
# A no-op on databases already holding the new values.
VALUE_MAP = {
    "1": "blocking",
    "0": "warning",
}

RESTRICT_COLUMNS = [
    f"sale_{kind}restrict_{field}_qty"
    for field in ("min", "max", "multiple_of")
    for kind in ("own_", "inherited_", "")
]

TABLES = ["product_category", "product_template", "product_product"]


@openupgrade.migrate()
def migrate(env, version):
    cr = env.cr
    for table in TABLES:
        for column in RESTRICT_COLUMNS:
            if not openupgrade.column_exists(cr, table, column):
                continue
            for old_value, new_value in VALUE_MAP.items():
                cr.execute(
                    "UPDATE %s SET %s = %s WHERE %s = %s",
                    (AsIs(table), AsIs(column), new_value, AsIs(column), old_value),
                )
