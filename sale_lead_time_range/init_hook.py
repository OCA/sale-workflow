def post_init_hook(env):
    """Filling new columns"""
    env.cr.execute(
        """
        UPDATE product_template
        SET sale_delay_range_value = sale_delay
        """
    )

    env.cr.execute(
        """
        UPDATE sale_order_line
        SET customer_lead_range_value = customer_lead
        """
    )
