from odoo import fields, models


class TestCiSale(models.Model):
    _name = 'test.ci.sale'
    _description = 'Test CI Sale'

    name = fields.Char(required=True)
    qty = fields.Integer()
