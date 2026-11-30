from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from sqlalchemy import and_, or_, func
from sqlalchemy.orm import Session

from app.core.logging import logger
from app.models.employee_model import Employee
from app.models.invoice_model import Invoice, InvoiceStatus, InvoiceType
from app.models.maintenance_model import (
    AdministrativeStatus,
    ExecutionStatus,
    Intervention,
    ReportStatus,
)
from app.models.notification_model import NotificationType
from app.models.partner_model import BusinessPartner
from app.models.planning_model import (
    PlanningCategory,
    PlanningEvent,
    PlanningPriority,
    PlanningRule,
    PlanningStatus,
)
from app.models.product_model import Product
from app.models.purchase_model import PurchaseOrder, PurchaseOrderStatus
from app.models.quote_model import Quote, QuoteStatus
from app.models.stock_model import StockBalance
from app.models.user_model import User
from app.models.vehicle_model import Vehicle
from app.schemas.planning_schemas import (
    PlanningEventCreate,
    PlanningEventUpdate,
    PlanningEventReschedule,
    PlanningRuleUpdate,
    PlanningStats,
    PlanningSyncResponse,
)
from app.services.notification_services import NotificationService


class PlanningService:
    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def calculate_reminder_at(start_date: datetime, reminder_minutes: Optional[int]) -> Optional[datetime]:
        if reminder_minutes is None or reminder_minutes < 0:
            return None
        return start_date - timedelta(minutes=reminder_minutes)

    @classmethod
    def create_event(
        cls,
        db: Session,
        data: PlanningEventCreate,
        user_id: Optional[int] = None,
    ) -> PlanningEvent:
        """Create a manual planning event."""
        reminder_at = cls.calculate_reminder_at(data.start_date, data.reminder_minutes)

        event = PlanningEvent(
            title=data.title,
            description=data.description,
            category=data.category,
            priority=data.priority,
            status=data.status,
            start_date=data.start_date,
            end_date=data.end_date,
            is_all_day=data.is_all_day,
            is_automatic=False,
            reminder_minutes=data.reminder_minutes,
            reminder_at=reminder_at,
            is_reminder_sent=False,
            assigned_to_id=data.assigned_to_id,
            assigned_employee_id=data.assigned_employee_id,
            created_by_id=user_id,
            notes=data.notes,
            completed_at=cls._now() if data.status == PlanningStatus.COMPLETED else None,
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return event

    @classmethod
    def update_event(
        cls,
        db: Session,
        event_id: int,
        data: PlanningEventUpdate,
    ) -> Optional[PlanningEvent]:
        """Update an existing planning event."""
        event = db.query(PlanningEvent).filter(PlanningEvent.id == event_id).first()
        if not event:
            return None

        update_dict = data.model_dump(exclude_unset=True)

        # Handle status transitions
        if "status" in update_dict:
            new_status = update_dict["status"]
            if new_status == PlanningStatus.COMPLETED and event.status != PlanningStatus.COMPLETED:
                event.completed_at = cls._now()
            elif new_status != PlanningStatus.COMPLETED:
                event.completed_at = None

        for field, value in update_dict.items():
            setattr(event, field, value)

        # Recalculate reminder_at if timing or reminder changed
        if "start_date" in update_dict or "reminder_minutes" in update_dict:
            event.reminder_at = cls.calculate_reminder_at(event.start_date, event.reminder_minutes)
            event.is_reminder_sent = False

        event.updated_at = cls._now()
        db.commit()
        db.refresh(event)
        return event

    @classmethod
    def reschedule_event(
        cls,
        db: Session,
        event_id: int,
        data: PlanningEventReschedule,
    ) -> Optional[PlanningEvent]:
        """Move / reschedule an event (used for calendar drag-and-drop or date modification)."""
        event = db.query(PlanningEvent).filter(PlanningEvent.id == event_id).first()
        if not event:
            return None

        event.start_date = data.start_date
        event.end_date = data.end_date
        event.reminder_at = cls.calculate_reminder_at(event.start_date, event.reminder_minutes)
        event.is_reminder_sent = False
        event.updated_at = cls._now()

        db.commit()
        db.refresh(event)
        return event

    @classmethod
    def complete_event(cls, db: Session, event_id: int) -> Optional[PlanningEvent]:
        """Quick mark as completed."""
        event = db.query(PlanningEvent).filter(PlanningEvent.id == event_id).first()
        if not event:
            return None

        event.status = PlanningStatus.COMPLETED
        event.completed_at = cls._now()
        event.updated_at = cls._now()
        db.commit()
        db.refresh(event)
        return event

    @classmethod
    def delete_event(cls, db: Session, event_id: int) -> bool:
        """Delete an event. Manual events are fully deleted; automatic events can also be removed if requested."""
        event = db.query(PlanningEvent).filter(PlanningEvent.id == event_id).first()
        if not event:
            return False

        db.delete(event)
        db.commit()
        return True

    @classmethod
    def get_event(cls, db: Session, event_id: int) -> Optional[PlanningEvent]:
        return db.query(PlanningEvent).filter(PlanningEvent.id == event_id).first()

    @classmethod
    def get_events(
        cls,
        db: Session,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        category: Optional[PlanningCategory] = None,
        priority: Optional[PlanningPriority] = None,
        status: Optional[PlanningStatus] = None,
        is_automatic: Optional[bool] = None,
        search: Optional[str] = None,
        is_overdue: Optional[bool] = None,
        limit: int = 250,
        offset: int = 0,
        scope_filters: Optional[list] = None,
    ) -> Tuple[List[PlanningEvent], int]:
        """Retrieve filtered planning events with total count.

        `scope_filters` (optional) restricts the visible events for non-administrator
        accounts (see planning_router). None keeps the original, unscoped behaviour.
        """
        now = cls._now()
        query = db.query(PlanningEvent)
        if scope_filters:
            query = query.filter(*scope_filters)

        if start_date and end_date:
            # Overlap condition: event starts before range end AND (event has no end_date or ends after range start)
            query = query.filter(
                PlanningEvent.start_date <= end_date,
                or_(
                    PlanningEvent.end_date.is_(None),
                    PlanningEvent.end_date >= start_date,
                    PlanningEvent.start_date >= start_date,
                ),
            )
        elif start_date:
            query = query.filter(PlanningEvent.start_date >= start_date)
        elif end_date:
            query = query.filter(PlanningEvent.start_date <= end_date)

        if category:
            query = query.filter(PlanningEvent.category == category)
        if priority:
            query = query.filter(PlanningEvent.priority == priority)
        if status:
            query = query.filter(PlanningEvent.status == status)
        if is_automatic is not None:
            query = query.filter(PlanningEvent.is_automatic == is_automatic)

        if is_overdue is True:
            query = query.filter(
                PlanningEvent.start_date < now,
                PlanningEvent.status.notin_([PlanningStatus.COMPLETED, PlanningStatus.CANCELLED]),
            )

        if search:
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    PlanningEvent.title.ilike(term),
                    PlanningEvent.description.ilike(term),
                    PlanningEvent.notes.ilike(term),
                    PlanningEvent.source_ref.ilike(term),
                )
            )

        total = query.count()
        events = (
            query.order_by(PlanningEvent.start_date.asc(), PlanningEvent.priority.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return events, total

    @classmethod
    def get_stats(cls, db: Session, scope_filters: Optional[list] = None) -> PlanningStats:
        """Compute key planning statistics and indicators.

        `scope_filters` (optional) restricts the counted events to those visible to
        the account. None keeps the original, global behaviour.
        """
        scope = list(scope_filters or [])
        now = cls._now()
        today_start = datetime(now.year, now.month, now.day, 0, 0, 0, tzinfo=timezone.utc)
        today_end = today_start + timedelta(days=1)
        week_end = today_start + timedelta(days=7)

        total = db.query(PlanningEvent).filter(*scope).count()
        pending = db.query(PlanningEvent).filter(*scope).filter(
            PlanningEvent.status.in_([PlanningStatus.TODO, PlanningStatus.IN_PROGRESS])
        ).count()
        completed = db.query(PlanningEvent).filter(*scope).filter(PlanningEvent.status == PlanningStatus.COMPLETED).count()
        overdue = db.query(PlanningEvent).filter(*scope).filter(
            PlanningEvent.start_date < now,
            PlanningEvent.status.notin_([PlanningStatus.COMPLETED, PlanningStatus.CANCELLED]),
        ).count()

        today_cnt = db.query(PlanningEvent).filter(*scope).filter(
            PlanningEvent.start_date >= today_start,
            PlanningEvent.start_date < today_end,
            PlanningEvent.status.notin_([PlanningStatus.CANCELLED]),
        ).count()

        week_cnt = db.query(PlanningEvent).filter(*scope).filter(
            PlanningEvent.start_date >= today_start,
            PlanningEvent.start_date < week_end,
            PlanningEvent.status.notin_([PlanningStatus.CANCELLED]),
        ).count()

        # By category
        cat_counts = (
            db.query(PlanningEvent.category, func.count(PlanningEvent.id))
            .filter(*scope)
            .group_by(PlanningEvent.category)
            .all()
        )
        by_category = {cat.value if hasattr(cat, "value") else str(cat): count for cat, count in cat_counts}

        # By priority
        prio_counts = (
            db.query(PlanningEvent.priority, func.count(PlanningEvent.id))
            .filter(*scope)
            .filter(PlanningEvent.status.notin_([PlanningStatus.COMPLETED, PlanningStatus.CANCELLED]))
            .group_by(PlanningEvent.priority)
            .all()
        )
        by_priority = {prio.value if hasattr(prio, "value") else str(prio): count for prio, count in prio_counts}

        # By status
        status_counts = (
            db.query(PlanningEvent.status, func.count(PlanningEvent.id))
            .filter(*scope)
            .group_by(PlanningEvent.status)
            .all()
        )
        by_status = {st.value if hasattr(st, "value") else str(st): count for st, count in status_counts}

        return PlanningStats(
            total_events=total,
            pending_events=pending,
            completed_events=completed,
            overdue_events=overdue,
            today_events=today_cnt,
            week_events=week_cnt,
            upcoming_7_days=week_cnt,
            by_category=by_category,
            by_priority=by_priority,
            by_status=by_status,
        )

    # =========================================================================
    # CONFIGURABLE RULES MANAGEMENT
    # =========================================================================
    @classmethod
    def get_rules(cls, db: Session) -> List[PlanningRule]:
        return db.query(PlanningRule).order_by(PlanningRule.category, PlanningRule.id).all()

    @classmethod
    def update_rule(cls, db: Session, rule_id: int, data: PlanningRuleUpdate) -> Optional[PlanningRule]:
        rule = db.query(PlanningRule).filter(PlanningRule.id == rule_id).first()
        if not rule:
            return None

        update_dict = data.model_dump(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(rule, field, value)

        rule.updated_at = cls._now()
        db.commit()
        db.refresh(rule)
        return rule

    @classmethod
    def get_rule_map(cls, db: Session) -> Dict[str, PlanningRule]:
        rules = db.query(PlanningRule).all()
        return {r.rule_code: r for r in rules}

    # =========================================================================
    # INTELLIGENT SYNCHRONIZATION WITH ERP MODULES
    # =========================================================================
    @classmethod
    def _upsert_auto_event(
        cls,
        db: Session,
        rule: PlanningRule,
        source_type: str,
        source_id: int,
        source_ref: str,
        title: str,
        description: str,
        start_date: datetime,
        end_date: Optional[datetime] = None,
        priority: Optional[PlanningPriority] = None,
        status: PlanningStatus = PlanningStatus.TODO,
        notes: Optional[str] = None,
    ) -> Tuple[PlanningEvent, bool]:
        """
        Idempotent upsert of an automatic event linked to a source ERP document.
        Never duplicates an existing event.
        Returns (event, is_created).
        """
        event = (
            db.query(PlanningEvent)
            .filter(
                PlanningEvent.source_type == source_type,
                PlanningEvent.source_id == source_id,
                PlanningEvent.event_rule_code == rule.rule_code,
            )
            .first()
        )

        effective_priority = priority or rule.default_priority
        reminder_at = cls.calculate_reminder_at(start_date, rule.default_reminder_minutes)

        if not event:
            event = PlanningEvent(
                title=title,
                description=description,
                category=rule.category,
                priority=effective_priority,
                status=status,
                start_date=start_date,
                end_date=end_date,
                is_all_day=False,
                is_automatic=True,
                source_type=source_type,
                source_id=source_id,
                source_ref=source_ref,
                event_rule_code=rule.rule_code,
                reminder_minutes=rule.default_reminder_minutes,
                reminder_at=reminder_at,
                is_reminder_sent=False,
                notes=notes,
                completed_at=cls._now() if status == PlanningStatus.COMPLETED else None,
            )
            db.add(event)
            return event, True
        else:
            # Update existing event without touching manual overrides unnecessarily
            event.title = title
            event.description = description
            event.source_ref = source_ref
            # If date changed, update start_date & reminder_at
            if event.start_date != start_date or event.end_date != end_date:
                event.start_date = start_date
                event.end_date = end_date
                event.reminder_at = reminder_at
                event.is_reminder_sent = False

            # If rule dictates closure sync
            if rule.auto_complete_on_source_closure and status == PlanningStatus.COMPLETED:
                event.status = PlanningStatus.COMPLETED
                event.completed_at = cls._now()
            elif status == PlanningStatus.CANCELLED and event.status != PlanningStatus.CANCELLED:
                event.status = PlanningStatus.CANCELLED

            event.updated_at = cls._now()
            return event, False

    @classmethod
    def sync_all_modules(cls, db: Session) -> PlanningSyncResponse:
        """
        Comprehensive intelligent synchronization of all ERP modules into the Administrator Planning.
        Follows strictly all business rules:
        - Commercial Quotes & Invoices
        - Purchase Orders & Supplier Invoices
        - SAV Interventions, Work Orders & Reports
        - Vehicle Fleet maintenance & expirations
        - Minimum stock alerts
        """
        now = cls._now()
        rules = cls.get_rule_map(db)
        created_count = 0
        updated_count = 0
        completed_count = 0

        # ---------------------------------------------------------------------
        # 1. COMMERCIAL — DEVIS (QUOTES)
        # ---------------------------------------------------------------------
        r_quote = rules.get("COMMERCIAL_QUOTE_FOLLOWUP")
        if r_quote and r_quote.is_enabled:
            quotes = db.query(Quote).all()
            for q in quotes:
                client_name = q.customer.trade_name or q.customer.legal_name if q.customer else "Client"
                if q.status in [QuoteStatus.DRAFT, QuoteStatus.SENT]:
                    # Target date: valid_until if available, otherwise quote_date + lead_days
                    target_date = q.valid_until if q.valid_until else (q.quote_date + timedelta(days=r_quote.lead_days or 7))
                    prio = PlanningPriority.URGENT if target_date < now else PlanningPriority.NORMAL
                    title = f"Relance Devis : {q.reference} - {client_name}"
                    desc = f"Devis {q.reference} pour {client_name}. Montant TTC: {q.total_ttc:,.2f} DH. Suivre la confirmation du devis."
                    evt, created = cls._upsert_auto_event(
                        db=db,
                        rule=r_quote,
                        source_type="quote",
                        source_id=q.id,
                        source_ref=q.reference,
                        title=title,
                        description=desc,
                        start_date=target_date,
                        priority=prio,
                        status=PlanningStatus.TODO,
                    )
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1
                elif q.status in [QuoteStatus.ACCEPTED, QuoteStatus.REJECTED]:
                    # If quote already accepted or rejected -> close existing planning reminder
                    evt = (
                        db.query(PlanningEvent)
                        .filter(
                            PlanningEvent.source_type == "quote",
                            PlanningEvent.source_id == q.id,
                            PlanningEvent.event_rule_code == r_quote.rule_code,
                        )
                        .first()
                    )
                    if evt and evt.status not in [PlanningStatus.COMPLETED, PlanningStatus.CANCELLED]:
                        evt.status = PlanningStatus.COMPLETED if q.status == QuoteStatus.ACCEPTED else PlanningStatus.CANCELLED
                        evt.completed_at = now
                        evt.notes = f"Devis {q.status.value} le {now.strftime('%d/%m/%Y')}"
                        completed_count += 1

        # ---------------------------------------------------------------------
        # 2. COMMERCIAL — FACTURES CLIENTS (CUSTOMER INVOICES)
        # ---------------------------------------------------------------------
        r_inv_due = rules.get("COMMERCIAL_INVOICE_DUE")
        r_inv_over = rules.get("COMMERCIAL_INVOICE_OVERDUE")
        if (r_inv_due and r_inv_due.is_enabled) or (r_inv_over and r_inv_over.is_enabled):
            cust_invoices = db.query(Invoice).filter(Invoice.invoice_type == InvoiceType.CUSTOMER).all()
            for inv in cust_invoices:
                client_name = inv.customer.trade_name or inv.customer.legal_name if inv.customer else "Client"
                target_date = inv.due_date if inv.due_date else (inv.invoice_date + timedelta(days=30))

                if inv.status in [InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE]:
                    is_late = target_date < now
                    active_rule = r_inv_over if (is_late and r_inv_over and r_inv_over.is_enabled) else r_inv_due
                    if active_rule and active_rule.is_enabled:
                        prio = PlanningPriority.URGENT if is_late else PlanningPriority.HIGH
                        status_label = "EN RETARD DE PAIEMENT" if is_late else "Échéance proche"
                        title = f"{'🚨 ' if is_late else ''}Facture vente : {inv.reference} ({client_name})"
                        desc = f"Facture {inv.reference} - Statut: {status_label}. Reste dû: {inv.amount_due:,.2f} DH (Total TTC: {inv.total_ttc:,.2f} DH)."
                        evt, created = cls._upsert_auto_event(
                            db=db,
                            rule=active_rule,
                            source_type="invoice",
                            source_id=inv.id,
                            source_ref=inv.reference,
                            title=title,
                            description=desc,
                            start_date=target_date,
                            priority=prio,
                            status=PlanningStatus.TODO,
                        )
                        if created:
                            created_count += 1
                        else:
                            updated_count += 1
                elif inv.status == InvoiceStatus.PAID:
                    # Invoice is fully paid -> Complete both due and overdue planning events!
                    for code in ["COMMERCIAL_INVOICE_DUE", "COMMERCIAL_INVOICE_OVERDUE"]:
                        evt = (
                            db.query(PlanningEvent)
                            .filter(
                                PlanningEvent.source_type == "invoice",
                                PlanningEvent.source_id == inv.id,
                                PlanningEvent.event_rule_code == code,
                            )
                            .first()
                        )
                        if evt and evt.status != PlanningStatus.COMPLETED:
                            evt.status = PlanningStatus.COMPLETED
                            evt.completed_at = now
                            evt.notes = f"Facture soldée à 100% le {now.strftime('%d/%m/%Y')}"
                            completed_count += 1

        # ---------------------------------------------------------------------
        # 3. ACHATS — COMMANDES FOURNISSEURS (PURCHASE ORDERS)
        # ---------------------------------------------------------------------
        r_po = rules.get("PURCHASE_ORDER_EXPECTED")
        if r_po and r_po.is_enabled:
            po_list = db.query(PurchaseOrder).all()
            for po in po_list:
                sup_name = po.supplier.trade_name or po.supplier.legal_name if po.supplier else "Fournisseur"
                if po.status in [PurchaseOrderStatus.APPROVED, PurchaseOrderStatus.PENDING]:
                    target_date = po.expected_date if po.expected_date else (po.order_date + timedelta(days=7))
                    title = f"Réception prévue achat : {po.reference} - {sup_name}"
                    desc = f"Commande fournisseur {po.reference}. Montant TTC: {po.total_ttc:,.2f} DH. Vérifier la réception au dépôt."
                    evt, created = cls._upsert_auto_event(
                        db=db,
                        rule=r_po,
                        source_type="purchase_order",
                        source_id=po.id,
                        source_ref=po.reference,
                        title=title,
                        description=desc,
                        start_date=target_date,
                        priority=PlanningPriority.NORMAL,
                        status=PlanningStatus.TODO,
                    )
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1
                elif po.status == PurchaseOrderStatus.RECEIVED:
                    evt = (
                        db.query(PlanningEvent)
                        .filter(
                            PlanningEvent.source_type == "purchase_order",
                            PlanningEvent.source_id == po.id,
                            PlanningEvent.event_rule_code == r_po.rule_code,
                        )
                        .first()
                    )
                    if evt and evt.status != PlanningStatus.COMPLETED:
                        evt.status = PlanningStatus.COMPLETED
                        evt.completed_at = now
                        completed_count += 1

        # ---------------------------------------------------------------------
        # 4. ACHATS — FACTURES FOURNISSEURS (SUPPLIER INVOICES)
        # ---------------------------------------------------------------------
        r_sup_inv = rules.get("PURCHASE_INVOICE_DUE")
        if r_sup_inv and r_sup_inv.is_enabled:
            sup_invoices = db.query(Invoice).filter(Invoice.invoice_type == InvoiceType.SUPPLIER).all()
            for inv in sup_invoices:
                sup_name = inv.supplier.trade_name or inv.supplier.legal_name if inv.supplier else "Fournisseur"
                target_date = inv.due_date if inv.due_date else (inv.invoice_date + timedelta(days=30))

                if inv.status in [InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE]:
                    is_late = target_date < now
                    title = f"Facture achat à payer : {inv.reference} ({sup_name})"
                    desc = f"Facture d'achat {inv.reference}. Reste à payer au fournisseur : {inv.amount_due:,.2f} DH."
                    prio = PlanningPriority.URGENT if is_late else PlanningPriority.HIGH
                    evt, created = cls._upsert_auto_event(
                        db=db,
                        rule=r_sup_inv,
                        source_type="invoice",
                        source_id=inv.id,
                        source_ref=inv.reference,
                        title=title,
                        description=desc,
                        start_date=target_date,
                        priority=prio,
                        status=PlanningStatus.TODO,
                    )
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1
                elif inv.status == InvoiceStatus.PAID:
                    evt = (
                        db.query(PlanningEvent)
                        .filter(
                            PlanningEvent.source_type == "invoice",
                            PlanningEvent.source_id == inv.id,
                            PlanningEvent.event_rule_code == r_sup_inv.rule_code,
                        )
                        .first()
                    )
                    if evt and evt.status != PlanningStatus.COMPLETED:
                        evt.status = PlanningStatus.COMPLETED
                        evt.completed_at = now
                        completed_count += 1

        # ---------------------------------------------------------------------
        # 5. SAV & INTERVENTIONS
        # ---------------------------------------------------------------------
        r_interv_sched = rules.get("SAV_INTERVENTION_SCHEDULED")
        r_interv_report = rules.get("SAV_REPORT_VALIDATION")
        r_interv_overdue = rules.get("SAV_OVERDUE_CLOSURE")

        interventions = db.query(Intervention).all()
        for interv in interventions:
            client_name = interv.customer.trade_name or interv.customer.legal_name if interv.customer else "Client"
            tech_name = f"{interv.technician.first_name} {interv.technician.last_name}" if interv.technician else "Non assigné"
            eq_name = interv.equipment.designation if interv.equipment else "Équipement"
            target_start = interv.scheduled_start or interv.date_start or now
            target_end = interv.scheduled_end

            # A. Scheduled intervention follow-up
            if r_interv_sched and r_interv_sched.is_enabled:
                if interv.execution_status in [
                    ExecutionStatus.SCHEDULED,
                    ExecutionStatus.IN_PROGRESS,
                    ExecutionStatus.SUSPENDED,
                ]:
                    # Check if overdue
                    is_over = target_start < now and interv.execution_status != ExecutionStatus.COMPLETED
                    rule_to_use = r_interv_overdue if (is_over and r_interv_overdue and r_interv_overdue.is_enabled) else r_interv_sched
                    prio = PlanningPriority.URGENT if is_over else PlanningPriority.HIGH
                    title = f"{'⚠️ EN RETARD : ' if is_over else ''}Intervention SAV : {interv.intervention_code} - {client_name}"
                    type_label = interv.intervention_type.value if hasattr(interv.intervention_type, 'value') else str(interv.intervention_type)
                    desc = f"Intervention {interv.intervention_code} ({type_label}). Site: {interv.site or 'Sur site'}. Instrument: {eq_name}. Technicien: {tech_name}. Statut: {interv.execution_status.value}."
                    evt, created = cls._upsert_auto_event(
                        db=db,
                        rule=rule_to_use,
                        source_type="intervention",
                        source_id=interv.id,
                        source_ref=interv.intervention_code,
                        title=title,
                        description=desc,
                        start_date=target_start,
                        end_date=target_end,
                        priority=prio,
                        status=PlanningStatus.TODO,
                    )
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1

                elif interv.administrative_status == AdministrativeStatus.CANCELLED:
                    # Cancel planning event
                    for r_code in ["SAV_INTERVENTION_SCHEDULED", "SAV_OVERDUE_CLOSURE"]:
                        evt = (
                            db.query(PlanningEvent)
                            .filter(
                                PlanningEvent.source_type == "intervention",
                                PlanningEvent.source_id == interv.id,
                                PlanningEvent.event_rule_code == r_code,
                            )
                            .first()
                        )
                        if evt and evt.status != PlanningStatus.CANCELLED:
                            evt.status = PlanningStatus.CANCELLED
                            evt.updated_at = now
                            completed_count += 1

                elif interv.administrative_status == AdministrativeStatus.CLOSED:
                    # Closed intervention
                    for r_code in ["SAV_INTERVENTION_SCHEDULED", "SAV_OVERDUE_CLOSURE", "SAV_REPORT_VALIDATION"]:
                        evt = (
                            db.query(PlanningEvent)
                            .filter(
                                PlanningEvent.source_type == "intervention",
                                PlanningEvent.source_id == interv.id,
                                PlanningEvent.event_rule_code == r_code,
                            )
                            .first()
                        )
                        if evt and evt.status != PlanningStatus.COMPLETED:
                            evt.status = PlanningStatus.COMPLETED
                            evt.completed_at = now
                            completed_count += 1

            # B. Technical Report Validation Needed
            if r_interv_report and r_interv_report.is_enabled:
                if interv.execution_status == ExecutionStatus.COMPLETED and interv.report_status in [
                    ReportStatus.DRAFT,
                    ReportStatus.PENDING_VALIDATION,
                ]:
                    title = f"Validation Rapport SAV : {interv.intervention_code} ({client_name})"
                    desc = f"L'intervention {interv.intervention_code} est terminée sur site. Le rapport technique nécessite la validation et le visa du Responsable SAV."
                    evt, created = cls._upsert_auto_event(
                        db=db,
                        rule=r_interv_report,
                        source_type="intervention",
                        source_id=interv.id,
                        source_ref=interv.intervention_code,
                        title=title,
                        description=desc,
                        start_date=interv.actual_completion_time or now,
                        priority=PlanningPriority.HIGH,
                        status=PlanningStatus.TODO,
                    )
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1
                elif interv.report_status == ReportStatus.VALIDATED:
                    evt = (
                        db.query(PlanningEvent)
                        .filter(
                            PlanningEvent.source_type == "intervention",
                            PlanningEvent.source_id == interv.id,
                            PlanningEvent.event_rule_code == r_interv_report.rule_code,
                        )
                        .first()
                    )
                    if evt and evt.status != PlanningStatus.COMPLETED:
                        evt.status = PlanningStatus.COMPLETED
                        evt.completed_at = now
                        completed_count += 1

        # ---------------------------------------------------------------------
        # 6. VÉHICULES & FLOTTE (VEHICLES & FLEET)
        # ---------------------------------------------------------------------
        r_fleet = rules.get("FLEET_MAINTENANCE_DUE")
        if r_fleet and r_fleet.is_enabled:
            vehicles = db.query(Vehicle).all()
            for v in vehicles:
                v_label = f"{v.brand} {v.model} ({v.registration_number})"

                # 6.1 Assurance
                if v.insurance_expiry:
                    # Alert if within 30 days or expired
                    if (v.insurance_expiry - now) <= timedelta(days=30):
                        is_exp = v.insurance_expiry < now
                        title = f"{'🚨 EXPIRÉ : ' if is_exp else 'Échéance '}Assurance {v_label}"
                        desc = f"Police assurance {v.insurance_reference or 'N/A'}. Date d'échéance : {v.insurance_expiry.strftime('%d/%m/%Y')}."
                        evt, created = cls._upsert_auto_event(
                            db=db,
                            rule=r_fleet,
                            source_type="vehicle",
                            source_id=v.id,
                            source_ref=v.registration_number,
                            title=title,
                            description=desc,
                            start_date=v.insurance_expiry,
                            priority=PlanningPriority.URGENT if is_exp else PlanningPriority.HIGH,
                            status=PlanningStatus.TODO,
                        )
                        if created:
                            created_count += 1
                        else:
                            updated_count += 1

                # 6.2 Visite technique
                if v.technical_inspection_expiry:
                    if (v.technical_inspection_expiry - now) <= timedelta(days=30):
                        is_exp = v.technical_inspection_expiry < now
                        title = f"{'🚨 EXPIRÉ : ' if is_exp else 'Échéance '}Contrôle Technique {v_label}"
                        desc = f"Contrôle technique obligatoire pour véhicule étalonnage {v_label}. Échéance : {v.technical_inspection_expiry.strftime('%d/%m/%Y')}."
                        evt, created = cls._upsert_auto_event(
                            db=db,
                            rule=r_fleet,
                            source_type="vehicle",
                            source_id=v.id,
                            source_ref=v.registration_number,
                            title=title,
                            description=desc,
                            start_date=v.technical_inspection_expiry,
                            priority=PlanningPriority.URGENT if is_exp else PlanningPriority.NORMAL,
                            status=PlanningStatus.TODO,
                        )
                        if created:
                            created_count += 1
                        else:
                            updated_count += 1

        # ---------------------------------------------------------------------
        # 7. STOCK — ALERTES STOCK MINIMUM (LOW STOCK / OUT OF STOCK)
        # ---------------------------------------------------------------------
        r_stock = rules.get("STOCK_LOW_ALERT")
        if r_stock and r_stock.is_enabled:
            # Query products with stock tracking
            products = db.query(Product).filter(Product.track_stock == True, Product.is_active == True).all()
            for p in products:
                # Sum quantity across active warehouses
                total_qty = db.query(func.coalesce(func.sum(StockBalance.quantity), 0.0)).filter(
                    StockBalance.product_id == p.id
                ).scalar() or 0.0

                # Assume low threshold = 3 for demo / weighing components
                if total_qty <= 2.0:
                    title = f"Alerte Stock Bas : {p.sku} ({total_qty} en stock)"
                    desc = f"L'article {p.designation} (Réf: {p.sku}) a un stock critique ({total_qty} unités). Réapprovisionnement requis."
                    evt, created = cls._upsert_auto_event(
                        db=db,
                        rule=r_stock,
                        source_type="stock_product",
                        source_id=p.id,
                        source_ref=p.sku,
                        title=title,
                        description=desc,
                        start_date=now,
                        priority=PlanningPriority.HIGH if total_qty > 0 else PlanningPriority.URGENT,
                        status=PlanningStatus.TODO,
                    )
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1
                else:
                    # If stock replenished -> resolve event
                    evt = (
                        db.query(PlanningEvent)
                        .filter(
                            PlanningEvent.source_type == "stock_product",
                            PlanningEvent.source_id == p.id,
                            PlanningEvent.event_rule_code == r_stock.rule_code,
                        )
                        .first()
                    )
                    if evt and evt.status != PlanningStatus.COMPLETED:
                        evt.status = PlanningStatus.COMPLETED
                        evt.completed_at = now
                        completed_count += 1

        db.commit()

        total_active = db.query(PlanningEvent).filter(
            PlanningEvent.status.in_([PlanningStatus.TODO, PlanningStatus.IN_PROGRESS])
        ).count()

        logger.info(
            f"[PLANNING SYNC] Finished: created={created_count}, updated={updated_count}, "
            f"completed={completed_count}, total_active={total_active}"
        )

        return PlanningSyncResponse(
            success=True,
            created_count=created_count,
            updated_count=updated_count,
            completed_count=completed_count,
            total_active_events=total_active,
            message="Synchronisation intelligente de l'ERP effectuée avec succès.",
        )

    # =========================================================================
    # IN-APP NOTIFICATIONS & DUE REMINDERS DISPATCHER
    # =========================================================================
    @classmethod
    def check_and_dispatch_reminders(cls, db: Session) -> int:
        """
        Scans for due planning event reminders and dispatches real in-app notifications
        via NotificationService.
        """
        now = cls._now()
        due_events = (
            db.query(PlanningEvent)
            .filter(
                PlanningEvent.reminder_at.isnot(None),
                PlanningEvent.reminder_at <= now,
                PlanningEvent.is_reminder_sent == False,
                PlanningEvent.status.in_([PlanningStatus.TODO, PlanningStatus.IN_PROGRESS]),
            )
            .all()
        )

        dispatched = 0
        for event in due_events:
            notif_type = NotificationType.WARNING if event.priority in [
                PlanningPriority.HIGH,
                PlanningPriority.URGENT,
            ] else NotificationType.INFO

            notif = NotificationService.create_notification(
                db=db,
                title=f"Rappel Planning : {event.title}",
                message=event.description or f"Échéance prévue le {event.start_date.strftime('%d/%m/%Y à %H:%M')}",
                type=notif_type,
                user_id=event.assigned_to_id,
                link=f"/planning?event_id={event.id}",
            )
            event.is_reminder_sent = True
            event.notification_id = notif.id
            dispatched += 1

        db.commit()
        return dispatched
