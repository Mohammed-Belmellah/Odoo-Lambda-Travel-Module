# Fichier : lambda_travel/models/__init__.py

# -*- coding: utf-8 -*-
from . import config
from . import approval       # <- Doit être chargé avant travel_request
from . import travel_request