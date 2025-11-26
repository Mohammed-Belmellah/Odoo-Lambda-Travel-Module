# -*- coding: utf-8 -*-
from odoo import models, fields

class LambdaTravelConfig(models.Model):
    _name = 'lambda.travel.config'
    _description = 'Configuration des règles de déplacement'

    name = fields.Char(default="Configuration Principale", readonly=True)
    national_rate = fields.Float(
        string="Taux National (DH)", 
        default=700.0)
    international_rate = fields.Float(
        string="Taux International (DH)", 
        default=1500.0)
    plane_min_distance = fields.Integer(
        string="Distance Min Avion (km)", 
        default=500)
    plane_business_distance = fields.Integer(
        string="Distance Min Business (km)", 
        default=6000)
    
    # Remplacement du champ 'Text' par un Many2many
    national_country_ids = fields.Many2many(
        'res.country', 
        'lambda_travel_config_country_rel',
        'config_id', 'country_id',
        string="Pays considérés comme 'Nationaux'"
    )