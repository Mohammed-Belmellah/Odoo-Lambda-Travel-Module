# -*- coding: utf-8 -*-
from odoo import models, fields

class LambdaTravelApproval(models.Model):
    _name = 'lambda.travel.approval'
    _description = 'Historique des approbations'
    _order = 'date desc'

    request_id = fields.Many2one(
        'lambda.travel.request', 
        string="Demande", 
        required=True, 
        ondelete='cascade')
    action = fields.Selection([
        ('submitted','Soumis'),
        ('approved','Approuvé'),
        ('rejected','Refusé'),
        ('daf','DAF'),
        ('done','Réalisé')
    ], string="Action")
    actor_id = fields.Many2one('res.users', string="Acteur", default=lambda self: self.env.user)
    date = fields.Datetime(string="Date", default=fields.Datetime.now)
    comment = fields.Text(string="Commentaire")