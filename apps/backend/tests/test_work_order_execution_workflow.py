import pytest
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.user_model import User
from app.models.partner_model import BusinessPartner, PartnerType
from app.models.maintenance_model import (
    Equipment,
    EquipmentType,
    EquipmentStatus,
    Intervention,
    InterventionRequest,
    AdministrativeStatus,
    ExecutionStatus,
    TechnicalResult,
    ReportStatus,
    CommissioningDecision,
    MetrologicalConformity,
    InterventionStatus,
    InterventionType,
    InterventionPriority,
)
from app.schemas.maintenance_schemas import InterventionUpdate
from app.services.maintenance_services import InterventionService


@pytest.fixture(autouse=True)
def db_clean_and_bootstrap():
    """Override conftest's db_clean_and_bootstrap to keep in-memory SQLite isolated and avoid postgres dependency."""
    yield


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database for testing business rules without touching PostgreSQL."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    # Seed base partner, equipment, user
    user = User(
        email="tech.lead@pesage2000.ma",
        password_hash="fakehashedpassword",
        first_name="Responsable",
        last_name="Technique",
        is_active=True,
    )
    session.add(user)

    partner = BusinessPartner(
        code="CLI-2026-0001",
        legal_name="Ciments du Maroc SA",
        trade_name="Cimar Ain Sebaa",
        partner_type=PartnerType.CUSTOMER,
        city="Casablanca",
    )
    session.add(partner)
    session.commit()

    equipment = Equipment(
        equipment_code="EQ-2026-0001",
        customer_id=partner.id,
        designation="Pont-Bascule Métallique 60T",
        equipment_type=EquipmentType.PONTS_BASCULES,
        status=EquipmentStatus.OPERATIONAL,
        capacity_max=60000.0,
        capacity_min=400.0,
        has_active_contract=True,
    )
    session.add(equipment)
    session.commit()

    yield session

    session.close()


def _create_sample_intervention(db, **kwargs) -> Intervention:
    """Helper to create a standard intervention in SCHEDULED state."""
    defaults = {
        "intervention_code": "INT-2026-0099",
        "work_order_code": "OT-2026-0099",
        "customer_id": 1,
        "equipment_id": 1,
        "date_start": datetime.now(timezone.utc),
        "intervention_type": InterventionType.CORRECTIVE_MAINTENANCE,
        "priority": InterventionPriority.HIGH,
        "status": InterventionStatus.SCHEDULED,
        "administrative_status": AdministrativeStatus.AUTHORIZED,
        "execution_status": ExecutionStatus.SCHEDULED,
        "technical_result": TechnicalResult.PENDING,
        "report_status": ReportStatus.DRAFT,
        "commissioning_decision": CommissioningDecision.PENDING,
        "metrological_conformity": MetrologicalConformity.NON_APPLICABLE,
        "problem_description": "Erreur d'indication constatée par le client",
        "created_by": 1,
    }
    defaults.update(kwargs)
    intervention = Intervention(**defaults)
    db.add(intervention)
    db.commit()
    db.refresh(intervention)
    return intervention


# =========================================================================
# TEST 1 : Exécution en cours sans résultat final
# =========================================================================
def test_case_1_execution_in_progress_without_final_result(db_session):
    """
    Cas 1 : Un technicien ou manager démarre l'intervention et enregistre l'avancement
    (diagnostic, trappes démontées) alors que le travail n'est pas terminé.
    Aucun résultat technique final n'est exigé prématurément.
    """
    intervention = _create_sample_intervention(db_session)
    assert intervention.execution_status == ExecutionStatus.SCHEDULED
    assert intervention.technical_result == TechnicalResult.PENDING

    # Mise à jour avec exécution en cours et résultat technique encore PENDING
    payload = InterventionUpdate(
        execution_status=ExecutionStatus.IN_PROGRESS,
        work_performed="Démontage des trappes et nettoyage de fosse en cours",
        technical_result=TechnicalResult.PENDING,
        commissioning_decision=CommissioningDecision.PENDING,
        report_status=ReportStatus.DRAFT,
    )
    updated = InterventionService.update_intervention(db_session, intervention.id, payload)

    assert updated.execution_status == ExecutionStatus.IN_PROGRESS
    assert updated.technical_result == TechnicalResult.PENDING
    assert updated.report_status == ReportStatus.DRAFT
    assert "Démontage des trappes" in updated.work_performed


# =========================================================================
# TEST 2 : Exécution terminée avec résultat technique renseigné
# =========================================================================
def test_case_2_execution_completed_with_technical_result(db_session):
    """
    Cas 2 : L'intervention est achevée sur site avec un résultat technique explicite
    (ex: REPAIRED_TESTED) et une décision de remise en service (ex: AUTHORIZED).
    Le dossier passe à COMPLETED et PENDING_VALIDATION.
    """
    intervention = _create_sample_intervention(db_session)

    payload = InterventionUpdate(
        execution_status=ExecutionStatus.COMPLETED,
        report_status=ReportStatus.PENDING_VALIDATION,
        work_performed="Remplacement capteur charge 30T, étalonnage avec masses étalons classe M1",
        technical_result=TechnicalResult.REPAIRED_TESTED,
        commissioning_decision=CommissioningDecision.AUTHORIZED,
        metrological_conformity=MetrologicalConformity.CONFORME,
    )
    updated = InterventionService.update_intervention(db_session, intervention.id, payload)

    assert updated.execution_status == ExecutionStatus.COMPLETED
    assert updated.technical_result == TechnicalResult.REPAIRED_TESTED
    assert updated.commissioning_decision == CommissioningDecision.AUTHORIZED
    assert updated.report_status == ReportStatus.PENDING_VALIDATION


# =========================================================================
# TEST 3 : Exécution terminée avec résultat vide ou PENDING
# =========================================================================
def test_case_3_execution_completed_with_empty_or_pending_result(db_session):
    """
    Cas 3 : Tentative de marquer l'exécution comme terminée (COMPLETED) alors que
    le résultat technique final est vide ou resté à PENDING.
    La validation métier backend DOIT bloquer avec le message exact requis :
    « Phase E : Le résultat technique final doit être explicite. »
    """
    intervention = _create_sample_intervention(db_session)

    payload = InterventionUpdate(
        execution_status=ExecutionStatus.COMPLETED,
        work_performed="Travaux réalisés sans statuer sur le résultat",
        technical_result=TechnicalResult.PENDING,
        commissioning_decision=CommissioningDecision.AUTHORIZED,
    )

    with pytest.raises(HTTPException) as exc_info:
        InterventionService.update_intervention(db_session, intervention.id, payload)

    assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
    assert exc_info.value.detail == "Phase E : Le résultat technique final doit être explicite."


# =========================================================================
# TEST 4 : Modification d'une exécution existante
# =========================================================================
def test_case_4_modification_of_existing_execution(db_session):
    """
    Cas 4 : Modification d'un OT existant (ex: ajustement des heures passées,
    des observations ou passage de PARTIALLY_RESOLVED à REPAIRED_TESTED).
    Les relations métier et données existantes doivent être préservées.
    """
    intervention = _create_sample_intervention(
        db_session,
        execution_status=ExecutionStatus.IN_PROGRESS,
        work_performed="Première phase de tests",
        travel_hours=1.0,
        work_hours=2.0,
    )

    # Modification de l'exécution
    payload = InterventionUpdate(
        work_performed="Première phase de tests + réglage de linéarité complet",
        travel_hours=1.5,
        work_hours=3.5,
        observations="Mesures stables après réglage",
    )
    updated = InterventionService.update_intervention(db_session, intervention.id, payload)

    assert updated.travel_hours == 1.5
    assert updated.work_hours == 3.5
    assert "réglage de linéarité complet" in updated.work_performed
    assert updated.observations == "Mesures stables après réglage"
    # Vérification préservation des relations
    assert updated.customer_id == intervention.customer_id
    assert updated.equipment_id == intervention.equipment_id
    assert updated.work_order_code == "OT-2026-0099"


# =========================================================================
# TEST 5 : Intervention nécessitant une deuxième intervention
# =========================================================================
def test_case_5_intervention_requiring_second_visit(db_session):
    """
    Cas 5 : L'intervention nécessite une pièce de rechange indisponible ou une
    deuxième visite sur site. Le résultat technique est explicitement
    ADDITIONAL_VISIT_REQUIRED ou WAITING_PARTS.
    """
    intervention = _create_sample_intervention(db_session)

    payload = InterventionUpdate(
        execution_status=ExecutionStatus.COMPLETED,
        report_status=ReportStatus.PENDING_VALIDATION,
        work_performed="Diagnostic approfondi : boîte de jonction corrodée, remplacement requis.",
        technical_result=TechnicalResult.ADDITIONAL_VISIT_REQUIRED,
        commissioning_decision=CommissioningDecision.RESTRICTED,
        next_steps="Prévoir 2ème visite avec kit boîte de jonction IP68 et masses étalons",
    )
    updated = InterventionService.update_intervention(db_session, intervention.id, payload)

    assert updated.execution_status == ExecutionStatus.COMPLETED
    assert updated.technical_result == TechnicalResult.ADDITIONAL_VISIT_REQUIRED
    assert updated.commissioning_decision == CommissioningDecision.RESTRICTED
    assert "Prévoir 2ème visite" in updated.next_steps


# =========================================================================
# TEST 6 : OT terminé mais intervention non clôturée
# =========================================================================
def test_case_6_work_order_completed_but_not_closed(db_session):
    """
    Cas 6 : L'exécution technique de l'OT est terminée (COMPLETED), mais
    l'intervention n'est PAS encore clôturée administrativement ni financièrement.
    Le statut administratif reste AUTHORIZED (et non CLOSED).
    """
    intervention = _create_sample_intervention(db_session)

    payload = InterventionUpdate(
        execution_status=ExecutionStatus.COMPLETED,
        report_status=ReportStatus.PENDING_VALIDATION,
        work_performed="Maintenance préventive complète",
        technical_result=TechnicalResult.MAINTENANCE_DONE,
        commissioning_decision=CommissioningDecision.AUTHORIZED,
    )
    updated = InterventionService.update_intervention(db_session, intervention.id, payload)

    # Exécution technique terminée
    assert updated.execution_status == ExecutionStatus.COMPLETED
    # MAIS clôture non déclenchée
    assert updated.administrative_status != AdministrativeStatus.CLOSED
    assert updated.administrative_status == AdministrativeStatus.AUTHORIZED
    assert updated.closed_at is None
    assert updated.is_locked is False


# =========================================================================
# TEST 7 : Résultat technique sauvegardé puis affiché à nouveau
# =========================================================================
def test_case_7_technical_result_saved_and_reloaded(db_session):
    """
    Cas 7 : Le résultat technique sauvegardé (ex: REPAIRED_TESTED ou WAITING_PARTS)
    est persisté en base et restitué fidèlement lors de la réinterrogation,
    sans être réécrasé ou réinitialisé à PENDING.
    """
    intervention = _create_sample_intervention(db_session)

    # Sauvegarde initiale avec résultat WAITING_PARTS
    payload = InterventionUpdate(
        execution_status=ExecutionStatus.SUSPENDED,
        work_performed="Démontage effectué, attente capteur",
        technical_result=TechnicalResult.WAITING_PARTS,
        commissioning_decision=CommissioningDecision.REFUSED,
    )
    InterventionService.update_intervention(db_session, intervention.id, payload)

    # Rechargement complet depuis la base de données
    db_session.expire_all()
    reloaded = InterventionService.get_intervention_by_id(db_session, intervention.id)

    assert reloaded.technical_result == TechnicalResult.WAITING_PARTS
    assert reloaded.commissioning_decision == CommissioningDecision.REFUSED
    assert reloaded.execution_status == ExecutionStatus.SUSPENDED
