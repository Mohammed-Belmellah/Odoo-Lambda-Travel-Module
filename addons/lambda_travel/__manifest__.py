# -*- coding: utf-8 -*-
{
    'name': 'Lambda Travel - Gestion des déplacements',
    'version': '1.0',
    'summary': 'Gestion des demandes de déplacements pour les employés',
    'description': """
        Module Odoo pour créer et gérer des demandes de déplacement 
        avec un workflow d'approbation (Manager et DAF).
    """,
    'category': 'Human Resources',
    'author': 'Votre Nom',
    'depends': ['base', 'hr', 'fleet', 'mail'],
    
    'data': [
        # 1. Sécurité (Groupes, ACL, Règles)
        'security/security.xml',
        'security/ir.model.access.csv',
        'security/record_rules.xml',
        
        # 2. Données (Séquence, Données de config par défaut)
        'data/travel_sequence.xml',
        'data/travel_config_data.xml',
        
        # 3. Vues
        'views/travel_config_views.xml', # Vue de configuration
        'views/travel_request_views.xml', # Vue des demandes
        'views/approval_views.xml', # Vue de l'historique
    ],
    'assets': {
    'web.assets_backend': [
        'lambda_travel/static/src/css/layout_fix.css',
    ],
},
    'post_init_hook': 'post_init_add_national_countries',
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}