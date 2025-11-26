# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, AccessError, UserError
import logging

_logger = logging.getLogger(__name__)

class LambdaTravelRequest(models.Model):
    _name = "lambda.travel.request"
    _description = "Demande de déplacement"
    _rec_name = "name"
    _order = "create_date desc"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    # ------------------------
    # Champs
    # ------------------------
    name = fields.Char(string="Réf", required=True, copy=False, readonly=True, default="New", tracking=True)
    employee_id = fields.Many2one(
        'hr.employee', string="Employé", required=True, tracking=True,
        default=lambda self: self.env.user.employee_id
    )
    start_date = fields.Date(string="Date début", required=True, tracking=True, default=fields.Date.context_today)
    end_date = fields.Date(string="Date fin", required=True, tracking=True)

    country_id = fields.Many2one('res.country', string="Pays", required=True, tracking=True)
    city = fields.Char(string="Ville", tracking=True)

    distance_km = fields.Float(string="Distance (km)", required=True, tracking=True)

    transport_mode = fields.Selection(
        [
            ('voiture', 'Voiture'),
            ('train', 'Train'),
            ('avion', 'Avion'),
            ('bus', 'Bus'),
            ('autre', 'Autre'),
        ],
        string="Mode de transport", required=True, tracking=True
    )

    vehicle_id = fields.Many2one('fleet.vehicle', string="Véhicule")

    flight_class = fields.Selection(
        [
            ('none', 'Aucune'),
            ('eco', 'Économique'),
            ('bus', 'Business'),
        ],
        string="Classe vol", default='none', tracking=True
    )

    order_attachment_ids = fields.Many2many('ir.attachment', string="Ordres de mission")

    nb_days = fields.Integer(string="Nombre de jours", compute='_compute_nb_days', store=True)
    amount_total = fields.Float(string="Montant total (DH)", compute='_compute_amount', store=True)

    state = fields.Selection(
        [
            ('draft', 'Brouillon'),
            ('to_manager', 'Soumis au manager'),
            ('approved', 'Approuvé (en attente DAF)'),
            ('daf', 'Pris en charge DAF'),
            ('rejected', 'Refusé'),
            ('done', 'Réalisé'),
        ],
        default='draft', string="Statut", index=True, tracking=True
    )

    note = fields.Text(string="Note")
    approval_ids = fields.One2many(
        'lambda.travel.approval', 'request_id',
        string="Historique d'approbation", readonly=True
    )

    # ------------------------
    # Création
    # ------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'employee_id' not in vals or not vals.get('employee_id'):
                emp = self.env.user.employee_id
                if emp:
                    vals['employee_id'] = emp.id
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('lambda.travel.request') or 'New'
        return super().create(vals_list)

    # ------------------------
    # Contraintes & Computes
    # ------------------------
    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for r in self:
            if r.start_date and r.end_date and r.start_date > r.end_date:
                raise ValidationError(_("La date de début doit être antérieure ou égale à la date de fin."))

    @api.depends('start_date', 'end_date')
    def _compute_nb_days(self):
        for r in self:
            if r.start_date and r.end_date:
                delta = (r.end_date - r.start_date).days + 1
                r.nb_days = delta if delta > 0 else 0
            else:
                r.nb_days = 0

    @api.depends('nb_days', 'country_id')
    def _compute_amount(self):
        """
        Calcul robuste:
         - si nb_days == 0 -> 0
         - si cfg existe et a des pays nationaux -> utilise cette liste
         - sinon fallback pays de la société; sinon code 'MA'
         - toujours définir 'rate' (pas d'UnboundLocalError)
        """
        Config = self.env['lambda.travel.config']
        cfg = Config.search([], limit=1)
        company_country = self.env.company.country_id

        for r in self:
            # valeurs par défaut
            r.amount_total = 0.0
            if not r.nb_days:
                continue  # rien à faire, jours non définis
            # détermine si national
            national = False
            if r.country_id:
                if cfg and cfg.national_country_ids:
                    national = r.country_id.id in cfg.national_country_ids.ids
                else:
                    if company_country:
                        national = (r.country_id.id == company_country.id)
                    else:
                        national = (r.country_id.code == 'MA')  # dernier fallback
            # choisit le rate de manière sûre
            if cfg:
                rate = cfg.national_rate if national else cfg.international_rate
            else:
                _logger.warning("Configuration 'lambda.travel.config' non trouvée. Utilisation des valeurs par défaut.")
                rate = 700.0 if national else 1500.0
            # applique
            r.amount_total = float(r.nb_days) * float(rate)

    @api.constrains('transport_mode', 'distance_km', 'flight_class')
    def _check_plane_rules(self):
        cfg = self.env['lambda.travel.config'].search([], limit=1)
        min_dist = cfg.plane_min_distance if cfg else 500
        bus_dist = cfg.plane_business_distance if cfg else 6000
        for r in self:
            if r.transport_mode == 'avion':
                if r.flight_class == 'none':
                    raise ValidationError(_(
                        "Si le mode de transport est 'Avion', vous devez sélectionner une classe de vol (Économique ou Business)."
                    ))
                if r.distance_km < min_dist:
                    raise ValidationError(_("Les avions ne sont autorisés que pour les distances >= %s km.") % min_dist)
                if r.distance_km >= bus_dist and r.flight_class != 'bus':
                    raise ValidationError(_("Pour les distances >= %s km, la classe Business est requise.") % bus_dist)
                if r.distance_km < bus_dist and r.flight_class == 'bus':
                    raise ValidationError(_("La classe Business n'est autorisée que pour les distances >= %s km.") % bus_dist)

    # ------------------------
    # Logs d'approbation
    # ------------------------
    def _log_approval(self, action, comment=False):
        self.ensure_one()
        try:
            self.env['lambda.travel.approval'].create({
                'request_id': self.id,
                'action': action,
                'actor_id': self.env.uid,
                'comment': comment or '',
            })
        except Exception:
            _logger.exception(
                "Échec de l'enregistrement de l'approbation pour la demande %s action %s", self.id, action
            )

    # ------------------------
    # Helpers Permissions
    # ------------------------
    def _user_is_manager_of(self, request):
        """True si user courant est manager hiérarchique du collaborateur de la demande."""
        user = self.env.user
        emp = request.employee_id
        if not emp:
            return False
        return bool(emp.parent_id and emp.parent_id.user_id and emp.parent_id.user_id.id == user.id)

    def _user_is_daf(self):
        return self.env.user.has_group('lambda_travel.group_lambda_daf')

    def _user_is_manager_group(self):
        return self.env.user.has_group('lambda_travel.group_lambda_manager')

    # ------------------------
    # Actions (workflow)
    # ------------------------
    def action_submit(self):
        """Soumettre : uniquement depuis 'draft' et par le propriétaire."""
        self = self.with_context(from_action_button=True)
        self.ensure_one()
        if not (self.employee_id.user_id and self.employee_id.user_id.id == self.env.uid):
            raise AccessError(_("Seul l'employé concerné peut soumettre sa demande."))
        if self.state != 'draft':
            raise UserError(_("Impossible de soumettre : la demande n'est plus en Brouillon."))
        self.state = 'to_manager'
        self.message_post(body=_("Demande soumise au manager."))
        self._log_approval('submitted')
        return True

    def action_manager_approve(self):
        """
        Manager approve only if:
         - user is in manager group (or admin)
         - user is the hierarchical manager of the employee
         - current state == 'to_manager'
        """
        self = self.with_context(from_action_button=True)
        self.ensure_one()
        if not (self._user_is_manager_group() or self.env.user.has_group('base.group_system')):
            raise AccessError(_("Vous devez être manager pour approuver des demandes."))
        if not self._user_is_manager_of(self) and not self.env.user.has_group('base.group_system'):
            raise AccessError(_("Vous n'êtes pas le manager hiérarchique du demandeur."))
        if self.state != 'to_manager':
            raise UserError(_("Seules les demandes en attente du manager (to_manager) peuvent être approuvées."))
        self.state = 'approved'
        self.message_post(body=_("Demande approuvée par le manager."))
        self._log_approval('approved')
        return True

    def action_reject(self, comment=None):
        """
        Manager can reject only when state == 'to_manager' (and must be hierarchical manager).
        DAF can reject when state in ('to_manager','approved','daf').
        Admin bypasses checks.
        """
        self = self.with_context(from_action_button=True)
        self.ensure_one()
        user = self.env.user
        allowed = False
        if user.has_group('base.group_system'):
            allowed = True
        elif self._user_is_manager_group() and self._user_is_manager_of(self):
            if self.state != 'to_manager':
                raise UserError(_("Le manager ne peut refuser que les demandes en attente du manager (to_manager)."))
            allowed = True
        elif self._user_is_daf():
            if self.state not in ('to_manager', 'approved', 'daf'):
                raise UserError(_("La DAF ne peut refuser que des demandes en cours de traitement."))
            allowed = True
        if not allowed:
            raise AccessError(_("Vous n'êtes pas autorisé à refuser cette demande."))
        self.state = 'rejected'
        self.message_post(body=_("Demande refusée."))
        self._log_approval('rejected', comment or '')
        return True

    def action_daf_process(self):
        """DAF takes charge only if state == 'approved'."""
        self = self.with_context(from_action_button=True)
        self.ensure_one()
        if not (self._user_is_daf() or self.env.user.has_group('base.group_system')):
            raise AccessError(_("Vous devez appartenir à la DAF pour prendre en charge la demande."))
        if self.state != 'approved':
            raise UserError(_("La DAF ne peut prendre en charge que les demandes approuvées."))
        self.state = 'daf'
        self.message_post(body=_("Demande prise en charge par la DAF (achat billets, etc.)."))
        self._log_approval('daf')
        return True

    def action_done(self):
        """
        Mark as done:
          - owner can mark done only if state == 'daf'
          - DAF or admin can also mark done
          - manager cannot mark done
        """
        self = self.with_context(from_action_button=True)
        self.ensure_one()
        user = self.env.user
        if (self.employee_id.user_id and self.employee_id.user_id.id == user.id):
            if self.state != 'daf':
                raise UserError(_("Vous ne pouvez marquer réalisé que si la DAF a pris en charge la demande (état 'daf')."))
        else:
            if not (user.has_group('base.group_system') or self._user_is_daf()):
                raise AccessError(_("Vous n'êtes pas autorisé à marquer cette demande comme réalisée."))
        if self._user_is_manager_group() and not self._user_is_daf() and not user.has_group('base.group_system'):
            raise AccessError(_("Le manager n'est pas autorisé à marquer la demande comme réalisée."))
        self.state = 'done'
        self.message_post(body=_("Demande marquée comme réalisée."))
        self._log_approval('done')
        return True

    # ------------------------
    # Écritures & Suppressions
    # ------------------------
    def write(self, vals):
        """
        - Owner can edit only in draft.
        - After draft, ONLY DAF or system admin can edit the record (manager cannot),
          except when the write comes from a valid action button.
        - Block regressions of state (no going back to earlier step) except for DAF/admin.
        - Block direct state changes by unauthorized users (must use actions).
        """
        bypass = bool(self.env.context.get('from_action_button'))

        # Contrôles sur le changement d'état
        if 'state' in vals:
            for rec in self:
                old = rec.state
                new = vals.get('state')
                if old == new:
                    continue
                order = {'draft': 0, 'to_manager': 1, 'approved': 2, 'daf': 3, 'done': 4, 'rejected': 99}
                old_idx = order.get(old, 0)
                new_idx = order.get(new, 0)
                # anti-régression (toujours actif)
                if new_idx < old_idx and not (self.env.user.has_group('base.group_system') or self._user_is_daf()):
                    raise AccessError(_("Transition interdite : vous ne pouvez pas ramener la demande vers un état antérieur."))
            # interdire la modif directe si ça ne vient PAS d'un bouton
            if not (self.env.user.has_group('base.group_system') or self._user_is_daf() or bypass):
                raise AccessError(_("La modification directe du statut est interdite. Utilisez les boutons d'action."))

        # Permissions d'édition des champs (hors état)
        for rec in self:
            if rec.state == 'draft':
                if bypass or (rec.employee_id.user_id and rec.employee_id.user_id.id == self.env.uid) or self.env.user.has_group('base.group_system'):
                    continue
                raise AccessError(_("Impossible d'éditer : uniquement l'employé ou l'administrateur peuvent modifier en Brouillon."))
            else:
                # après brouillon : DAF/admin OU écriture issue d'un bouton d'action
                if self.env.user.has_group('base.group_system') or self._user_is_daf() or bypass:
                    continue
                raise AccessError(_("Impossible d'éditer une demande après soumission : seules la DAF ou un administrateur peuvent modifier."))

        return super().write(vals)

    def unlink(self):
        # Only DAF or admin can delete, and only for draft or rejected
        for rec in self:
            if not (self._user_is_daf() or self.env.user.has_group('base.group_system')):
                raise AccessError(_("Seule la DAF (ou un administrateur) peut supprimer une demande."))
            if rec.state not in ('draft', 'rejected'):
                raise UserError(_("Seules les demandes en Brouillon ou Refusées peuvent être supprimées."))
        return super().unlink()
