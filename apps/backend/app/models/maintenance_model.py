from datetime import datetime, timezone
from enum import Enum as PyEnum
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Table,
    Column,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


# ----------------------------------------------------
# ENUMS
# ----------------------------------------------------
class InstrumentCategory(str, PyEnum):
    IPFNA = "IPFNA"  # Instruments de Pesage à Fonctionnement Non Automatique
    IPFA = "IPFA"    # Instruments de Pesage à Fonctionnement Automatique


class AccuracyClass(str, PyEnum):
    CLASSE_I = "CLASSE_I"      # Spéciale (I) - Balances analytiques
    CLASSE_II = "CLASSE_II"    # Fine (II) - Laboratoire / Précision
    CLASSE_III = "CLASSE_III"  # Moyenne (III) - Ponts-bascules / Commerce / Industrie
    CLASSE_IIII = "CLASSE_IIII"# Ordinaire (IIII) - Pesage gros volumes
    CLASSE_X = "CLASSE_X"      # Automatique (Trieuses, ensacheuses X(x))
    CLASSE_Y = "CLASSE_Y"      # Automatique (Trémies, totalisateurs continus Y(y))


class EquipmentType(str, PyEnum):
    PONTS_BASCULES = "PONTS_BASCULES"  # Ponts-bascules
    BALANCES_INDUSTRIELLES = "BALANCES_INDUSTRIELLES"  # Balances industrielles
    BALANCES_PLATEFORMES = "BALANCES_PLATEFORMES"  # Balances plateformes
    INDICATEURS_POIDS = "INDICATEURS_POIDS"  # Indicateurs de poids
    CAPTEURS_CHARGE = "CAPTEURS_CHARGE"  # Capteurs de charge
    TERMINAUX_PESAGE = "TERMINAUX_PESAGE"  # Terminaux de pesage
    IMPRIMANTES_TICKETS = "IMPRIMANTES_TICKETS"  # Imprimantes de tickets
    TREMIE_PESEUSE = "TREMIE_PESEUSE"  # Trémie peseuse / Remplisseuse
    TRIEUSE_PONDERALE = "TRIEUSE_PONDERALE"  # Trieuse pondérale
    AUTRE = "AUTRE"  # Autre équipement


class EquipmentStatus(str, PyEnum):
    OPERATIONAL = "OPERATIONAL"  # En service / Opérationnel
    UNDER_MAINTENANCE = "UNDER_MAINTENANCE"  # En maintenance / Révision
    OUT_OF_SERVICE = "OUT_OF_SERVICE"  # Hors service / Panne
    DECOMMISSIONED = "DECOMMISSIONED"  # Réformé / Remplacé


class InterventionType(str, PyEnum):
    PREVENTIVE_MAINTENANCE = "PREVENTIVE_MAINTENANCE"  # Maintenance préventive
    CORRECTIVE_MAINTENANCE = "CORRECTIVE_MAINTENANCE"  # Maintenance corrective
    BREAKDOWN_REPAIR = "BREAKDOWN_REPAIR"  # Dépannage
    REPAIR = "REPAIR"  # Réparation atelier/site
    ADJUSTMENT = "ADJUSTMENT"  # Ajustage
    CALIBRATION = "CALIBRATION"  # Étalonnage
    METROLOGY_LEGAL = "METROLOGY_LEGAL"  # Vérification réglementaire
    STAMPING = "STAMPING"  # Poinçonnage
    INSTALLATION = "INSTALLATION"  # Installation
    COMMISSIONING = "COMMISSIONING"  # Mise en service
    INSPECTION = "INSPECTION"  # Inspection / Audit
    OTHER = "OTHER"  # Autre


class InterventionPriority(str, PyEnum):
    LOW = "LOW"  # Faible
    NORMAL = "NORMAL"  # Normale
    HIGH = "HIGH"  # Urgente
    CRITICAL = "CRITICAL"  # Critique


# Legacy single status kept for backward compatibility
class InterventionStatus(str, PyEnum):
    SCHEDULED = "SCHEDULED"
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


# Distinct multi-dimensional statuses according to client SAV procedure
class RequestOrigin(str, PyEnum):
    CUSTOMER_CLAIM = "CUSTOMER_CLAIM"        # Réclamation client
    CONTRACT_PREVENTIVE = "CONTRACT_PREVENTIVE" # Échéance contrat préventif
    REGULATORY_DEADLINE = "REGULATORY_DEADLINE" # Échéance réglementaire / Poinçon
    INTERNAL_REQUEST = "INTERNAL_REQUEST"       # Demande interne / SAV
    OTHER = "OTHER"                             # Autre


class RequestStatus(str, PyEnum):
    RECEIVED = "RECEIVED"      # Reçue / En attente
    QUALIFIED = "QUALIFIED"    # Qualifiée commercialement
    IN_WORK_ORDER = "IN_WORK_ORDER" # Ordre de travail généré
    REJECTED = "REJECTED"      # Refusée / Non recevable
    CANCELLED = "CANCELLED"    # Annulée


class CommercialCoverage(str, PyEnum):
    UNDER_WARRANTY = "UNDER_WARRANTY"  # Sous garantie constructeur/vendeur
    UNDER_CONTRACT = "UNDER_CONTRACT"  # Couvert par contrat de maintenance actif
    BILLABLE = "BILLABLE"              # Prestation facturable (devis / accord requis)
    PENDING_REVIEW = "PENDING_REVIEW"  # En cours de qualification
    NON_BILLABLE = "NON_BILLABLE"      # Non facturable / Geste commercial / Interne



class AdministrativeStatus(str, PyEnum):
    DRAFT = "DRAFT"            # Brouillon
    QUALIFIED = "QUALIFIED"    # Demande / dossier qualifié
    AUTHORIZED = "AUTHORIZED"  # Autorisé (contrat, garantie ou devis accepté)
    CLOSED = "CLOSED"          # Clôturé administrativement & financièrement
    CANCELLED = "CANCELLED"    # Annulé


class ExecutionStatus(str, PyEnum):
    UNSCHEDULED = "UNSCHEDULED"  # À planifier
    SCHEDULED = "SCHEDULED"      # Planifié (date, tech, véhicule)
    IN_PROGRESS = "IN_PROGRESS"  # En cours d'exécution
    SUSPENDED = "SUSPENDED"      # Suspendu (attente pièces / accord)
    COMPLETED = "COMPLETED"      # Réalisé sur site


class TechnicalResult(str, PyEnum):
    PENDING = "PENDING"          # Non renseigné / En cours
    REPAIRED_TESTED = "REPAIRED_TESTED"  # Réparé et testé avec succès
    MAINTENANCE_DONE = "MAINTENANCE_DONE" # Maintenance effectuée
    PARTIALLY_RESOLVED = "PARTIALLY_RESOLVED" # Partiellement résolu
    UNRESOLVED = "UNRESOLVED"    # Non résolu
    ABORTED = "ABORTED"          # Intervention interrompue
    WAITING_PARTS = "WAITING_PARTS" # En attente de pièces de rechange
    ADDITIONAL_VISIT_REQUIRED = "ADDITIONAL_VISIT_REQUIRED" # Visite complémentaire requise


class ReportStatus(str, PyEnum):
    DRAFT = "DRAFT"              # En cours de rédaction
    PENDING_VALIDATION = "PENDING_VALIDATION" # Soumis, en attente de visa responsable
    VALIDATED = "VALIDATED"      # Validé techniquement (verrouillé)
    REJECTED = "REJECTED"        # Rejeté pour corrections


class FinancialStatus(str, PyEnum):
    PENDING = "PENDING"          # En attente de qualification
    UNDER_WARRANTY = "UNDER_WARRANTY" # Gratuit sous garantie
    UNDER_CONTRACT = "UNDER_CONTRACT" # Inclus dans contrat d'entretien
    TO_INVOICE = "TO_INVOICE"    # Validé, à facturer au client
    INVOICED = "INVOICED"        # Facturé (facture client générée)
    NON_BILLABLE = "NON_BILLABLE"# Non facturable (geste commercial / prise en charge)


class MetrologicalConformity(str, PyEnum):
    CONFORME = "CONFORME"
    NON_CONFORME = "NON_CONFORME"
    RESERVES = "RESERVES"
    NON_APPLICABLE = "NON_APPLICABLE"


class CommissioningDecision(str, PyEnum):
    AUTHORIZED = "AUTHORIZED"  # Remise en service autorisée
    RESTRICTED = "RESTRICTED"  # Remise en service avec restrictions
    REFUSED = "REFUSED"        # Remise en service refusée (équipement dangereux / non conforme)
    PENDING = "PENDING"        # En attente de décision


class ContractType(str, PyEnum):
    PREVENTIVE_ONLY = "PREVENTIVE_ONLY"          # Préventif uniquement
    PREVENTIVE_CORRECTIVE = "PREVENTIVE_CORRECTIVE" # Préventif + Dépannages inclus
    LEGAL_METROLOGY = "LEGAL_METROLOGY"          # Suivi métrologie légale & préparation poinçon
    FULL_SERVICE = "FULL_SERVICE"                # Intégral pièces & main d'œuvre


class ContractStatus(str, PyEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    EXPIRED = "EXPIRED"
    TERMINATED = "TERMINATED"


class TaskStatus(str, PyEnum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


# ----------------------------------------------------
# ASSOCIATION TABLE: Contract <-> Equipments
# ----------------------------------------------------
contract_equipments = Table(
    "contract_equipments",
    Base.metadata,
    Column("contract_id", Integer, ForeignKey("maintenance_contracts.id", ondelete="CASCADE"), primary_key=True),
    Column("equipment_id", Integer, ForeignKey("equipments.id", ondelete="CASCADE"), primary_key=True),
)


# ----------------------------------------------------
# MAINTENANCE CONTRACT (Contrats de Maintenance Client)
# ----------------------------------------------------
class MaintenanceContract(Base):
    __tablename__ = "maintenance_contracts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    contract_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    contract_type: Mapped[ContractType] = mapped_column(
        Enum(ContractType, name="maintenance_contract_type_enum", native_enum=False),
        default=ContractType.PREVENTIVE_ONLY,
        nullable=False,
    )
    status: Mapped[ContractStatus] = mapped_column(
        Enum(ContractStatus, name="maintenance_contract_status_enum", native_enum=False),
        default=ContractStatus.ACTIVE,
        nullable=False,
        index=True,
    )
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    periodicity_months: Mapped[int] = mapped_column(default=6, nullable=False)  # ex: 6 pour semestriel
    included_visits: Mapped[int] = mapped_column(default=2, nullable=False)
    completed_visits: Mapped[int] = mapped_column(default=0, nullable=False)
    amount_ht: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    customer = relationship("BusinessPartner", lazy="joined")
    creator = relationship("User", lazy="joined")
    equipments: Mapped[List["Equipment"]] = relationship(
        "Equipment",
        secondary=contract_equipments,
        back_populates="contracts",
    )


# ----------------------------------------------------
# EQUIPMENT (Matériel Client Installé - Parc Instruments)
# ----------------------------------------------------
class Equipment(Base):
    __tablename__ = "equipments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    equipment_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"), nullable=False, index=True)
    designation: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    equipment_type: Mapped[EquipmentType] = mapped_column(
        Enum(EquipmentType, name="equipment_type_enum", native_enum=False),
        default=EquipmentType.PONTS_BASCULES,
        nullable=False,
        index=True,
    )
    # Metrological classification & characteristics
    instrument_category: Mapped[InstrumentCategory] = mapped_column(
        Enum(InstrumentCategory, name="instrument_category_enum", native_enum=False),
        default=InstrumentCategory.IPFNA,
        nullable=False,
        index=True,
    )
    accuracy_class: Mapped[Optional[AccuracyClass]] = mapped_column(
        Enum(AccuracyClass, name="accuracy_class_enum", native_enum=False),
        default=AccuracyClass.CLASSE_III,
        nullable=True,
    )
    brand: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    serial_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    client_asset_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # N° de repère / parc client
    model_approval_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # N° approbation LMDM / CE
    site_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    site_address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    installation_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Metrology parameters
    capacity_max: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)  # Portée Max (kg)
    capacity_min: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)  # Portée Min (kg)
    scale_interval_e: Mapped[Optional[float]] = mapped_column(Numeric(10, 3), nullable=True)  # Échelon de vérification e (kg ou g)
    scale_interval_d: Mapped[Optional[float]] = mapped_column(Numeric(10, 3), nullable=True)  # Échelon réel d (kg ou g)
    graduation: Mapped[Optional[float]] = mapped_column(Numeric(10, 3), nullable=True)  # Ancien champ conservé
    num_scale_intervals_n: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # n = Max/e

    # Markings, seals, verification history
    sealing_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Plombages et scellements constatés
    verification_sticker: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # Vignette verte / rouge
    last_verification_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_verification_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    warranty_end_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    has_active_contract: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    status: Mapped[EquipmentStatus] = mapped_column(
        Enum(EquipmentStatus, name="equipment_status_enum", native_enum=False),
        default=EquipmentStatus.OPERATIONAL,
        nullable=False,
        index=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    customer = relationship("BusinessPartner", lazy="joined")
    contracts: Mapped[List["MaintenanceContract"]] = relationship(
        "MaintenanceContract",
        secondary=contract_equipments,
        back_populates="equipments",
    )
    interventions: Mapped[List["Intervention"]] = relationship(
        "Intervention",
        back_populates="equipment",
        cascade="all, delete-orphan",
        order_by="Intervention.date_start.desc()",
    )
    requests: Mapped[List["InterventionRequest"]] = relationship(
        "InterventionRequest",
        back_populates="equipment",
        order_by="InterventionRequest.request_date.desc()",
    )


# ----------------------------------------------------
# INTERVENTION REQUEST (Demande d'Intervention SAV Client)
# ----------------------------------------------------
class InterventionRequest(Base):
    __tablename__ = "intervention_requests"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    request_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"), nullable=False, index=True)
    equipment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("equipments.id", ondelete="SET NULL"), nullable=True, index=True)
    request_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    contact_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    contact_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    contact_email: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    site_location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    request_origin: Mapped[RequestOrigin] = mapped_column(
        Enum(RequestOrigin, name="request_origin_enum", native_enum=False),
        default=RequestOrigin.CUSTOMER_CLAIM,
        nullable=False,
        index=True,
    )
    intervention_type: Mapped[InterventionType] = mapped_column(
        Enum(InterventionType, name="intervention_type_enum", native_enum=False),
        default=InterventionType.CORRECTIVE_MAINTENANCE,
        nullable=False,
        index=True,
    )
    urgency_level: Mapped[InterventionPriority] = mapped_column(
        Enum(InterventionPriority, name="intervention_priority_enum", native_enum=False),
        default=InterventionPriority.NORMAL,
        nullable=False,
        index=True,
    )
    client_symptom: Mapped[str] = mapped_column(Text, nullable=False)  # Symptôme déclaré par le client
    problem_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Motif détaillé

    # Commercial qualification
    commercial_coverage: Mapped[CommercialCoverage] = mapped_column(
        Enum(CommercialCoverage, name="commercial_coverage_enum", native_enum=False),
        default=CommercialCoverage.PENDING_REVIEW,
        nullable=False,
        index=True,
    )
    quote_id: Mapped[Optional[int]] = mapped_column(ForeignKey("quotes.id", ondelete="SET NULL"), nullable=True)
    customer_po_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # Bon de commande client
    authorization_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_authorized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus, name="request_status_enum", native_enum=False),
        default=RequestStatus.RECEIVED,
        nullable=False,
        index=True,
    )
    internal_comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    customer = relationship("BusinessPartner", lazy="joined")
    equipment: Mapped[Optional["Equipment"]] = relationship("Equipment", back_populates="requests", lazy="joined")
    quote = relationship("Quote", lazy="joined")
    creator = relationship("User", lazy="joined")
    intervention: Mapped[Optional["Intervention"]] = relationship("Intervention", back_populates="request", uselist=False)


# ----------------------------------------------------
# INTERVENTION (Ordre de Travail & Rapport d'Exécution SAV)
# ----------------------------------------------------
class Intervention(Base):
    __tablename__ = "interventions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    intervention_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    work_order_code: Mapped[Optional[str]] = mapped_column(String(50), unique=True, nullable=True, index=True)
    request_id: Mapped[Optional[int]] = mapped_column(ForeignKey("intervention_requests.id", ondelete="SET NULL"), nullable=True, index=True)

    customer_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"), nullable=False, index=True)
    equipment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("equipments.id", ondelete="SET NULL"), nullable=True, index=True)
    site: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    assigned_technician_id: Mapped[Optional[int]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    vehicle_id: Mapped[Optional[int]] = mapped_column(ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True, index=True)  # Flotte

    # Dates & Timers
    date_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    date_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    scheduled_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    scheduled_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_departure_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_arrival_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_completion_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    travel_hours: Mapped[float] = mapped_column(Numeric(5, 2), default=0.0, nullable=False)
    work_hours: Mapped[float] = mapped_column(Numeric(5, 2), default=0.0, nullable=False)

    intervention_type: Mapped[InterventionType] = mapped_column(
        Enum(InterventionType, name="intervention_type_enum", native_enum=False),
        default=InterventionType.PREVENTIVE_MAINTENANCE,
        nullable=False,
        index=True,
    )
    priority: Mapped[InterventionPriority] = mapped_column(
        Enum(InterventionPriority, name="intervention_priority_enum", native_enum=False),
        default=InterventionPriority.NORMAL,
        nullable=False,
        index=True,
    )

    # Legacy status field kept for backward compatibility
    status: Mapped[InterventionStatus] = mapped_column(
        Enum(InterventionStatus, name="intervention_status_enum", native_enum=False),
        default=InterventionStatus.SCHEDULED,
        nullable=False,
        index=True,
    )

    # Multi-dimensional status workflow
    administrative_status: Mapped[AdministrativeStatus] = mapped_column(
        Enum(AdministrativeStatus, name="administrative_status_enum", native_enum=False),
        default=AdministrativeStatus.DRAFT,
        nullable=False,
        index=True,
    )
    execution_status: Mapped[ExecutionStatus] = mapped_column(
        Enum(ExecutionStatus, name="execution_status_enum", native_enum=False),
        default=ExecutionStatus.UNSCHEDULED,
        nullable=False,
        index=True,
    )
    technical_result: Mapped[TechnicalResult] = mapped_column(
        Enum(TechnicalResult, name="technical_result_enum", native_enum=False),
        default=TechnicalResult.PENDING,
        nullable=False,
        index=True,
    )
    report_status: Mapped[ReportStatus] = mapped_column(
        Enum(ReportStatus, name="report_status_enum", native_enum=False),
        default=ReportStatus.DRAFT,
        nullable=False,
        index=True,
    )
    financial_status: Mapped[FinancialStatus] = mapped_column(
        Enum(FinancialStatus, name="financial_status_enum", native_enum=False),
        default=FinancialStatus.PENDING,
        nullable=False,
        index=True,
    )

    # Phase A: Initial State
    problem_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    initial_visual_condition: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    initial_sealings_condition: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    initial_zero_condition: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Phase B: Diagnostic
    diagnosis: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    controls_performed: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    root_cause_identified: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    unverified_hypotheses: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Phase C: Actions & Operations
    work_performed: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    adjustments_made: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tools_and_standards_used: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Phase D: Metrological Tests & Final Measures
    metrological_test_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    standard_weights_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metrological_tests_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)  # Essais justesse, excentration, etc.
    metrological_conformity: Mapped[MetrologicalConformity] = mapped_column(
        Enum(MetrologicalConformity, name="metrological_conformity_enum", native_enum=False),
        default=MetrologicalConformity.NON_APPLICABLE,
        nullable=False,
    )

    # Phase E: Conclusion & Commissioning
    observations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recommendations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    commissioning_decision: Mapped[CommissioningDecision] = mapped_column(
        Enum(CommissioningDecision, name="commissioning_decision_enum", native_enum=False),
        default=CommissioningDecision.PENDING,
        nullable=False,
    )
    commissioning_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    next_steps: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    subsequent_actions_required: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    next_maintenance_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_maintenance_mileage: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)

    # Costs
    labor_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    parts_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    travel_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    other_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    total_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)

    # Commercial linkages
    quote_id: Mapped[Optional[int]] = mapped_column(ForeignKey("quotes.id", ondelete="SET NULL"), nullable=True)
    sale_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sales.id", ondelete="SET NULL"), nullable=True)
    invoice_id: Mapped[Optional[int]] = mapped_column(ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True)

    # Signatures, Validation & Closure
    technician_signature: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    validated_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    validated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    validation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    client_signatory_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    client_signed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    client_signature_data: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    closed_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    closure_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    customer = relationship("BusinessPartner", lazy="joined")
    equipment: Mapped[Optional["Equipment"]] = relationship("Equipment", back_populates="interventions", lazy="joined")
    technician = relationship("Employee", lazy="joined", foreign_keys=[assigned_technician_id])
    vehicle = relationship("Vehicle", lazy="joined", foreign_keys=[vehicle_id])
    creator = relationship("User", lazy="joined", foreign_keys=[created_by])
    validator = relationship("User", lazy="joined", foreign_keys=[validated_by_id])
    closer = relationship("User", lazy="joined", foreign_keys=[closed_by_id])
    request: Mapped[Optional["InterventionRequest"]] = relationship("InterventionRequest", back_populates="intervention", foreign_keys=[request_id])
    quote = relationship("Quote", lazy="joined", foreign_keys=[quote_id])
    sale = relationship("Sale", lazy="joined", foreign_keys=[sale_id])
    invoice = relationship("Invoice", lazy="joined", foreign_keys=[invoice_id])

    tasks: Mapped[List["InterventionTask"]] = relationship(
        "InterventionTask",
        back_populates="intervention",
        cascade="all, delete-orphan",
        order_by="InterventionTask.order_index.asc(), InterventionTask.id.asc()",
    )
    parts: Mapped[List["InterventionPart"]] = relationship(
        "InterventionPart",
        back_populates="intervention",
        cascade="all, delete-orphan",
        order_by="InterventionPart.id.asc()",
    )


# ----------------------------------------------------
# INTERVENTION TASKS (Travaux / Étapes Réalisées)
# ----------------------------------------------------
class InterventionTask(Base):
    __tablename__ = "intervention_tasks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    intervention_id: Mapped[int] = mapped_column(ForeignKey("interventions.id", ondelete="CASCADE"), nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[TaskStatus] = mapped_column(
        Enum(TaskStatus, name="intervention_task_status_enum", native_enum=False),
        default=TaskStatus.PENDING,
        nullable=False,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    order_index: Mapped[int] = mapped_column(default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    intervention: Mapped["Intervention"] = relationship("Intervention", back_populates="tasks")


# ----------------------------------------------------
# INTERVENTION PARTS (Pièces / Consommables Utilisés)
# ----------------------------------------------------
class InterventionPart(Base):
    __tablename__ = "intervention_parts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    intervention_id: Mapped[int] = mapped_column(ForeignKey("interventions.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[Optional[int]] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)
    designation: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[float] = mapped_column(Numeric(10, 2), default=1.00, nullable=False)
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    tax_rate: Mapped[float] = mapped_column(Numeric(5, 2), default=20.00, nullable=False)
    total_ht: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    total_ttc: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    intervention: Mapped["Intervention"] = relationship("Intervention", back_populates="parts")
    product = relationship("Product", lazy="joined")
