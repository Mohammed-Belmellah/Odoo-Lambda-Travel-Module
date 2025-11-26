# lambda_travel/__init__.py
# lambda_travel/__init__.py
from . import models

def post_init_add_national_countries(cr, registry):
    """À l'installation, crée la config si absente et ajoute le pays de la société comme 'national'."""
    from odoo.api import Environment
    env = Environment(cr, SUPERUSER_ID, {})
    Config = env['lambda.travel.config']
    Company = env['res.company']

    cfg = Config.search([], limit=1)
    if not cfg:
        cfg = Config.create({})  # utilisera les defaults de travel_config_data.xml s'il existe

    # ajouter le pays de la société comme national (si défini)
    company_country = env.company.country_id
    if company_country and company_country not in cfg.national_country_ids:
        cfg.write({'national_country_ids': [(4, company_country.id)]})
