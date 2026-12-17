# Copyright 2026 KMEE
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.addons.account_payment_installment.controllers import (
    portal as installment_portal,
)


class PaymentPortal(installment_portal.PaymentPortal):
    @classmethod
    def _get_installment_documents(cls, custom_create_values, kwargs):
        documents = super()._get_installment_documents(custom_create_values, kwargs)
        documents["sale_order_id"] = cls._get_single_document_id(
            custom_create_values, "sale_order_ids"
        ) or kwargs.get("sale_order_id")
        return documents
