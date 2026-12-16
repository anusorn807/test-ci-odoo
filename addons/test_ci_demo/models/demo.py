from odoo import fields, models


class TestCiDemo(models.Model):
    _name = 'test.ci.demo'
    _description = 'Test CI Demo'

    name = fields.Char(required=True)
    note = fields.Text()
