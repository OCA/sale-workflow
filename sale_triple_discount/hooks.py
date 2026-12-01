# Copyright 2024-Today - Sylvain Le GAL (GRAP)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import logging

_logger = logging.getLogger(__name__)


def pre_init_hook(env):
    _logger.info("Initializing column discount1 on table sale_order_line")
    env.cr.execute(
        """
            ALTER TABLE sale_order_line
            ADD COLUMN IF NOT EXISTS discount1 numeric DEFAULT 0.0;
            ALTER TABLE sale_order_line
            ALTER COLUMN discount1 DROP DEFAULT;
        """
    )
    env.cr.execute(
        """
            UPDATE sale_order_line
            SET discount1 = discount
            WHERE discount != 0
        """
    )
