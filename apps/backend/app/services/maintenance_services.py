from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy import extract, func, or_
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.employee_model import Employee
from app.models.vehicle_model import Vehicle
from app.models.quote_model import Quote, QuoteStatus
from app.models.invoice_model import Invoice
from app.models.maintenance_model import (
    AccuracyClass,
    AdministrativeStatus,
    CommercialCoverage,
    CommissioningDecision,
    ContractStatus,
    ContractType,
    Equipment,
    EquipmentStatus,
    EquipmentType,
    ExecutionStatus,
    FinancialStatus,
    InstrumentCategory,
    Intervention,
    InterventionPart,
    InterventionPriority,
    InterventionRequest,
    InterventionStatus,
    InterventionTask,
    InterventionType,
    MaintenanceContract,
    MetrologicalConformity,
    ReportStatus,
    RequestOrigin,
    RequestStatus,
    TaskStatus,
    TechnicalResult,
)
from app.models.partner_model import BusinessPartner
from app.models.product_model import Product
from app.models.sale_model import Sale, SaleStatus
from app.schemas.maintenance_schemas import (
    ConvertToWorkOrderRequest,
    EquipmentCreate,

    EquipmentUpdate,
    InterventionClosureUpdate,
    InterventionCreate,
    InterventionPartCreate,
    InterventionPartUpdate,
    InterventionPlanCreate,
    InterventionRequestCreate,
    InterventionRequestUpdate,
    InterventionStatusUpdate,
    InterventionTaskCreate,
    InterventionTaskUpdate,
    InterventionUpdate,
    InterventionValidationUpdate,
    MaintenanceContractCreate,
    MaintenanceContractUpdate,
    MaintenanceStatsResponse,
)


# ----------------------------------------------------
# 1. EQUIPMENT SERVICE (Parc Instruments Clients)
# ----------------------------------------------------
class EquipmentService:
    @staticmethod
    def generate_equipment_code(db: Session) -> str:
        current_year = datetime.now(timezone.utc).year
        prefix = f"EQ-{current_year}-"
        count = (
            db.query(func.count(Equipment.id))
            .filter(Equipment.equipment_code.like(f"{prefix}%"))
            .scalar()
            or 0
        )
        return f"{prefix}{count + 1:04d}"

    @staticmethod
    def create_equipment(db: Session, data: EquipmentCreate) -> Equipment:
        customer = db.query(BusinessPartner).filter(BusinessPartner.id == data.customer_id).first()
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Client avec ID {data.customer_id} introuvable",
            )

        code = data.equipment_code or EquipmentService.generate_equipment_code(db)
        existing = db.query(Equipment).filter(Equipment.equipment_code == code).first()
        if existing:
            code = EquipmentService.generate_equipment_code(db)

        # Compute n = Max / e if both available
        n_intervals = data.num_scale_intervals_n
        if not n_intervals and data.capacity_max and data.scale_interval_e and data.scale_interval_e > 0:
            n_intervals = int(data.capacity_max / data.scale_interval_e)

        equipment = Equipment(
            equipment_code=code,
            customer_id=data.customer_id,
            designation=data.designation,
            equipment_type=data.equipment_type,
            instrument_category=data.instrument_category or InstrumentCategory.IPFNA,
            accuracy_class=data.accuracy_class or AccuracyClass.CLASSE_III,
            brand=data.brand,
            model=data.model,
            serial_number=data.serial_number,
            client_asset_number=data.client_asset_number,
            model_approval_number=data.model_approval_number,
            site_name=data.site_name,
            site_address=data.site_address,
            city=data.city,
            installation_date=data.installation_date,
            capacity_max=data.capacity_max,
            capacity_min=data.capacity_min,
            scale_interval_e=data.scale_interval_e,
            scale_interval_d=data.scale_interval_d,
            graduation=data.graduation or data.scale_interval_e,
            num_scale_intervals_n=n_intervals,
            sealing_notes=data.sealing_notes,
            verification_sticker=data.verification_sticker,
            last_verification_date=data.last_verification_date,
            next_verification_date=data.next_verification_date,
            warranty_end_date=data.warranty_end_date,
            has_active_contract=data.has_active_contract,
            status=data.status,
            notes=data.notes,
        )
        db.add(equipment)
        db.commit()
        db.refresh(equipment)
        return equipment

    @staticmethod
    def get_equipments(
        db: Session,
        customer_id: Optional[int] = None,
        equipment_type: Optional[str] = None,
        instrument_category: Optional[str] = None,
        equipment_status: Optional[str] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Equipment]:
        query = db.query(Equipment).options(joinedload(Equipment.customer))

        if customer_id:
            query = query.filter(Equipment.customer_id == customer_id)
        if equipment_type:
            try:
                eq_type = EquipmentType(equipment_type)
                query = query.filter(Equipment.equipment_type == eq_type)
            except ValueError:
                pass
        if instrument_category:
            try:
                cat = InstrumentCategory(instrument_category)
                query = query.filter(Equipment.instrument_category == cat)
            except ValueError:
                pass
        if equipment_status:
            try:
                st = EquipmentStatus(equipment_status)
                query = query.filter(Equipment.status == st)
            except ValueError:
                pass

        if search:
            search_filter = f"%{search}%"
            query = query.filter(
                or_(
                    Equipment.equipment_code.ilike(search_filter),
                    Equipment.designation.ilike(search_filter),
                    Equipment.serial_number.ilike(search_filter),
                    Equipment.client_asset_number.ilike(search_filter),
                    Equipment.brand.ilike(search_filter),
                    Equipment.model.ilike(search_filter),
                    Equipment.site_name.ilike(search_filter),
                    Equipment.city.ilike(search_filter),
                )
            )

        return query.order_by(Equipment.created_at.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def get_equipment_by_id(db: Session, equipment_id: int) -> Equipment:
        equipment = (
            db.query(Equipment)
            .options(
                joinedload(Equipment.customer),
                selectinload(Equipment.contracts),
                selectinload(Equipment.interventions).joinedload(Intervention.technician),
                selectinload(Equipment.requests),
            )
            .filter(Equipment.id == equipment_id)
            .first()
        )
        if not equipment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Instrument avec ID {equipment_id} introuvable",
            )
        return equipment

    @staticmethod
    def update_equipment(db: Session, equipment_id: int, data: EquipmentUpdate) -> Equipment:
        equipment = EquipmentService.get_equipment_by_id(db, equipment_id)
        update_data = data.model_dump(exclude_unset=True)

        if "customer_id" in update_data and update_data["customer_id"] is not None:
            customer = db.query(BusinessPartner).filter(BusinessPartner.id == update_data["customer_id"]).first()
            if not customer:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client introuvable")

        for key, value in update_data.items():
            setattr(equipment, key, value)

        db.commit()
        db.refresh(equipment)
        return equipment

    @staticmethod
    def delete_equipment(db: Session, equipment_id: int) -> bool:
        equipment = EquipmentService.get_equipment_by_id(db, equipment_id)
        db.delete(equipment)
        db.commit()
        return True

    @staticmethod
    def get_equipment_history(db: Session, equipment_id: int) -> List[Intervention]:
        equipment = EquipmentService.get_equipment_by_id(db, equipment_id)
        return (
            db.query(Intervention)
            .options(
                joinedload(Intervention.customer),
                joinedload(Intervention.equipment),
                joinedload(Intervention.technician),
                joinedload(Intervention.vehicle),
                joinedload(Intervention.creator),
                joinedload(Intervention.validator),
                joinedload(Intervention.quote),
                selectinload(Intervention.tasks),
                selectinload(Intervention.parts).joinedload(InterventionPart.product),
            )
            .filter(Intervention.equipment_id == equipment.id)
            .order_by(Intervention.date_start.desc(), Intervention.created_at.desc())
            .all()
        )


# ----------------------------------------------------
# 2. MAINTENANCE CONTRACT SERVICE
# ----------------------------------------------------
class MaintenanceContractService:
    @staticmethod
    def generate_contract_number(db: Session) -> str:
        year = datetime.now(timezone.utc).year
        prefix = f"CTR-{year}-"
        count = (
            db.query(func.count(MaintenanceContract.id))
            .filter(MaintenanceContract.contract_number.like(f"{prefix}%"))
            .scalar()
            or 0
        )
        return f"{prefix}{count + 1:04d}"

    @staticmethod
    def create_contract(db: Session, user_id: int, data: MaintenanceContractCreate) -> MaintenanceContract:
        customer = db.query(BusinessPartner).filter(BusinessPartner.id == data.customer_id).first()
        if not customer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client introuvable")

        number = MaintenanceContractService.generate_contract_number(db)
        contract = MaintenanceContract(
            contract_number=number,
            customer_id=data.customer_id,
            title=data.title,
            contract_type=data.contract_type,
            status=data.status,
            start_date=data.start_date,
            end_date=data.end_date,
            periodicity_months=data.periodicity_months,
            included_visits=data.included_visits,
            amount_ht=data.amount_ht,
            notes=data.notes,
            created_by=user_id,
        )

        if data.equipment_ids:
            equipments = db.query(Equipment).filter(Equipment.id.in_(data.equipment_ids)).all()
            contract.equipments = equipments
            # Mark equipments as having active contract
            for eq in equipments:
                eq.has_active_contract = True

        db.add(contract)
        db.commit()
        db.refresh(contract)
        return MaintenanceContractService.get_contract_by_id(db, contract.id)

    @staticmethod
    def get_contracts(
        db: Session,
        customer_id: Optional[int] = None,
        contract_type: Optional[str] = None,
        status_filter: Optional[str] = None,
        contract_status: Optional[str] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[MaintenanceContract]:
        query = db.query(MaintenanceContract).options(
            joinedload(MaintenanceContract.customer),
            selectinload(MaintenanceContract.equipments),
        )
        if customer_id:
            query = query.filter(MaintenanceContract.customer_id == customer_id)
        effective_status = status_filter or contract_status
        if effective_status:
            try:
                st = ContractStatus(effective_status)
                query = query.filter(MaintenanceContract.status == st)
            except ValueError:
                pass
        if contract_type:
            try:
                ct = ContractType(contract_type)
                query = query.filter(MaintenanceContract.contract_type == ct)
            except ValueError:
                pass
        if search:
            query = query.filter(
                or_(
                    MaintenanceContract.contract_number.ilike(f"%{search}%"),
                    MaintenanceContract.title.ilike(f"%{search}%"),
                )
            )
        return query.order_by(MaintenanceContract.created_at.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def get_contract_by_id(db: Session, contract_id: int) -> MaintenanceContract:
        contract = (
            db.query(MaintenanceContract)
            .options(
                joinedload(MaintenanceContract.customer),
                selectinload(MaintenanceContract.equipments),
                joinedload(MaintenanceContract.creator),
            )
            .filter(MaintenanceContract.id == contract_id)
            .first()
        )
        if not contract:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contrat introuvable")
        return contract

    @staticmethod
    def update_contract(db: Session, contract_id: int, data: MaintenanceContractUpdate) -> MaintenanceContract:
        contract = MaintenanceContractService.get_contract_by_id(db, contract_id)
        update_data = data.model_dump(exclude_unset=True)
        equipment_ids = update_data.pop("equipment_ids", None)

        for key, value in update_data.items():
            setattr(contract, key, value)

        if equipment_ids is not None:
            equipments = db.query(Equipment).filter(Equipment.id.in_(equipment_ids)).all()
            contract.equipments = equipments

        db.commit()
        db.refresh(contract)
        return MaintenanceContractService.get_contract_by_id(db, contract.id)

    @staticmethod
    def delete_contract(db: Session, contract_id: int) -> bool:
        contract = MaintenanceContractService.get_contract_by_id(db, contract_id)
        db.delete(contract)
        db.commit()
        return True


# ----------------------------------------------------
# 3. INTERVENTION REQUEST SERVICE (Demandes Client)
# ----------------------------------------------------
class InterventionRequestService:
    @staticmethod
    def generate_request_number(db: Session) -> str:
        year = datetime.now(timezone.utc).year
        prefix = f"DEM-{year}-"
        count = (
            db.query(func.count(InterventionRequest.id))
            .filter(InterventionRequest.request_number.like(f"{prefix}%"))
            .scalar()
            or 0
        )
        return f"{prefix}{count + 1:04d}"

    @staticmethod
    def create_request(db: Session, user_id: int, data: InterventionRequestCreate) -> InterventionRequest:
        customer = db.query(BusinessPartner).filter(BusinessPartner.id == data.customer_id).first()
        if not customer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client introuvable")

        coverage = data.commercial_coverage
        equipment = None
        if data.equipment_id:
            equipment = db.query(Equipment).filter(Equipment.id == data.equipment_id).first()
            if not equipment:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instrument introuvable")

            # Auto-detect coverage if not explicitly overridden
            now = datetime.now(timezone.utc)
            if coverage == CommercialCoverage.PENDING_REVIEW:
                if equipment.warranty_end_date and equipment.warranty_end_date >= now:
                    coverage = CommercialCoverage.UNDER_WARRANTY
                elif equipment.has_active_contract:
                    coverage = CommercialCoverage.UNDER_CONTRACT
                else:
                    coverage = CommercialCoverage.BILLABLE

        # Check non-billable auto-authorization and quote validation
        is_authorized = bool(
            data.is_authorized
            or (coverage in (CommercialCoverage.UNDER_WARRANTY, CommercialCoverage.UNDER_CONTRACT, CommercialCoverage.NON_BILLABLE))
            or (data.request_origin == RequestOrigin.INTERNAL_REQUEST)
        )

        if data.quote_id:
            quote = db.query(Quote).filter(Quote.id == data.quote_id).first()
            if not quote:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Devis lié introuvable")
            if quote.customer_id != data.customer_id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Le devis sélectionné n'appartient pas au client de cette demande.")
            if quote.status == QuoteStatus.REJECTED:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Impossible d'autoriser une demande avec un devis REFUSÉ. Nouveau devis ou accord nécessaire.",
                )
            if quote.status == QuoteStatus.ACCEPTED:
                is_authorized = True

        if data.customer_po_number:
            po_num = str(data.customer_po_number).strip()
            if po_num:
                sale = db.query(Sale).filter(Sale.reference == po_num).first()
                if not sale and po_num.isdigit():
                    sale = db.query(Sale).filter(Sale.id == int(po_num)).first()
                if sale:
                    if sale.customer_id != data.customer_id:
                        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Le bon de commande sélectionné n'appartient pas au client de cette demande.")
                    if sale.status == SaleStatus.CANCELLED:
                        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Le bon de commande client sélectionné est annulé.")
                is_authorized = True

        number = InterventionRequestService.generate_request_number(db)
        request = InterventionRequest(
            request_number=number,
            customer_id=data.customer_id,
            equipment_id=data.equipment_id,
            request_date=data.request_date or datetime.now(timezone.utc),
            contact_name=data.contact_name,
            contact_phone=data.contact_phone,
            contact_email=data.contact_email,
            site_location=data.site_location or (equipment.site_name if equipment else None),
            request_origin=data.request_origin,
            intervention_type=data.intervention_type,
            urgency_level=data.urgency_level,
            client_symptom=data.client_symptom,
            problem_details=data.problem_details,
            commercial_coverage=coverage,
            quote_id=data.quote_id,
            customer_po_number=data.customer_po_number,
            authorization_reference=data.authorization_reference,
            is_authorized=is_authorized,
            status=RequestStatus.QUALIFIED if is_authorized else RequestStatus.RECEIVED,
            internal_comments=data.internal_comments,
            created_by=user_id,
        )
        db.add(request)
        db.commit()
        db.refresh(request)
        return InterventionRequestService.get_request_by_id(db, request.id)

    @staticmethod
    def get_requests(
        db: Session,
        customer_id: Optional[int] = None,
        equipment_id: Optional[int] = None,
        status_filter: Optional[str] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[InterventionRequest]:
        query = db.query(InterventionRequest).options(
            joinedload(InterventionRequest.customer),
            joinedload(InterventionRequest.equipment),
            joinedload(InterventionRequest.quote),
            joinedload(InterventionRequest.creator),
        )
        if customer_id:
            query = query.filter(InterventionRequest.customer_id == customer_id)
        if equipment_id:
            query = query.filter(InterventionRequest.equipment_id == equipment_id)
        if status_filter:
            try:
                st = RequestStatus(status_filter)
                query = query.filter(InterventionRequest.status == st)
            except ValueError:
                pass
        if search:
            query = query.filter(
                or_(
                    InterventionRequest.request_number.ilike(f"%{search}%"),
                    InterventionRequest.client_symptom.ilike(f"%{search}%"),
                    InterventionRequest.site_location.ilike(f"%{search}%"),
                )
            )
        return query.order_by(InterventionRequest.request_date.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def get_request_by_id(db: Session, request_id: int) -> InterventionRequest:
        req = (
            db.query(InterventionRequest)
            .options(
                joinedload(InterventionRequest.customer),
                joinedload(InterventionRequest.equipment),
                joinedload(InterventionRequest.quote),
                joinedload(InterventionRequest.creator),
                joinedload(InterventionRequest.intervention),
            )
            .filter(InterventionRequest.id == request_id)
            .first()
        )
        if not req:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Demande introuvable")
        return req

    @staticmethod
    def update_request(db: Session, request_id: int, data: InterventionRequestUpdate) -> InterventionRequest:
        req = InterventionRequestService.get_request_by_id(db, request_id)
        update_data = data.model_dump(exclude_unset=True)
        target_customer_id = update_data.get("customer_id", req.customer_id)

        # Enforce commercial authorization rules
        if "quote_id" in update_data and update_data["quote_id"] is not None:
            quote = db.query(Quote).filter(Quote.id == update_data["quote_id"]).first()
            if not quote:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Devis lié introuvable")
            if quote.customer_id != target_customer_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Le devis sélectionné n'appartient pas au client de cette demande.",
                )
            if quote.status == QuoteStatus.REJECTED:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Impossible d'autoriser une demande avec un devis REFUSÉ. Nouveau devis ou accord nécessaire.",
                )
            if quote.status == QuoteStatus.ACCEPTED:
                update_data["is_authorized"] = True
                if req.status == RequestStatus.RECEIVED and "status" not in update_data:
                    update_data["status"] = RequestStatus.QUALIFIED

        if "customer_po_number" in update_data and update_data["customer_po_number"]:
            po_num = str(update_data["customer_po_number"]).strip()
            if po_num:
                sale = db.query(Sale).filter(Sale.reference == po_num).first()
                if not sale and po_num.isdigit():
                    sale = db.query(Sale).filter(Sale.id == int(po_num)).first()
                if sale:
                    if sale.customer_id != target_customer_id:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Le bon de commande sélectionné n'appartient pas au client de cette demande.",
                        )
                    if sale.status == SaleStatus.CANCELLED:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Le bon de commande client sélectionné est annulé.",
                        )
                update_data["is_authorized"] = True
                if req.status == RequestStatus.RECEIVED and "status" not in update_data:
                    update_data["status"] = RequestStatus.QUALIFIED

        coverage = update_data.get("commercial_coverage", req.commercial_coverage)
        origin = update_data.get("request_origin", req.request_origin)
        if (
            coverage in (CommercialCoverage.UNDER_WARRANTY, CommercialCoverage.UNDER_CONTRACT, CommercialCoverage.NON_BILLABLE)
            or origin == RequestOrigin.INTERNAL_REQUEST
        ):
            update_data["is_authorized"] = True
            if req.status == RequestStatus.RECEIVED and "status" not in update_data:
                update_data["status"] = RequestStatus.QUALIFIED

        for key, value in update_data.items():
            setattr(req, key, value)

        db.commit()
        db.refresh(req)
        return InterventionRequestService.get_request_by_id(db, req.id)

    @staticmethod
    def convert_to_work_order(
        db: Session,
        user_id: int,
        request_id: int,
        data: Optional[ConvertToWorkOrderRequest] = None,
    ) -> Intervention:
        """Converts an authorized service request into an active work order (Intervention)."""
        req = InterventionRequestService.get_request_by_id(db, request_id)
        if req.status == RequestStatus.IN_WORK_ORDER and req.intervention:
            return req.intervention

        # Check request status: rejected / cancelled requests cannot be converted
        if req.status == RequestStatus.REJECTED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cette demande d'intervention a été REFUSÉE. Impossible de lancer un ordre de travail sans accord commercial.",
            )
        if req.status == RequestStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cette demande d'intervention est ANNULÉE. Impossible de lancer un ordre de travail.",
            )

        # 1. Customer validation
        if not req.customer_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Client manquant : aucun client associé à cette demande d'intervention.",
            )
        customer = db.query(BusinessPartner).filter(BusinessPartner.id == req.customer_id).first()
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Client introuvable ou relation client invalide pour cette demande d'intervention.",
            )

        # 2. Apply optional explicit inputs from conversion payload if provided
        if data:
            if data.commercial_coverage is not None:
                req.commercial_coverage = data.commercial_coverage
            if data.quote_id is not None:
                req.quote_id = data.quote_id
            if data.customer_po_number is not None:
                req.customer_po_number = data.customer_po_number.strip() if data.customer_po_number else None
            if data.authorization_reference is not None:
                req.authorization_reference = data.authorization_reference.strip() if data.authorization_reference else None

        # 3. Check non-billable categories: UNDER_WARRANTY, UNDER_CONTRACT, NON_BILLABLE, or INTERNAL_REQUEST
        is_free_or_covered = (
            req.commercial_coverage in (
                CommercialCoverage.UNDER_WARRANTY,
                CommercialCoverage.UNDER_CONTRACT,
                CommercialCoverage.NON_BILLABLE,
            )
            or req.request_origin == RequestOrigin.INTERNAL_REQUEST
        )

        matched_sale_id: Optional[int] = None

        if is_free_or_covered:
            req.is_authorized = True
        else:
            # 4. Check commercial authorization for billable service
            # If quote is linked:
            if req.quote_id:
                quote = db.query(Quote).filter(Quote.id == req.quote_id).first()
                if not quote:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Devis lié introuvable.",
                    )
                if quote.customer_id != req.customer_id:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Le devis sélectionné n'appartient pas au client de cette demande.",
                    )
                if quote.status == QuoteStatus.REJECTED:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Le devis associé a été REFUSÉ. L'ordre de travail ne peut pas être lancé sans accord commercial.",
                    )
                if quote.status == QuoteStatus.ACCEPTED:
                    req.is_authorized = True
                    # Check if quote was converted to a sale
                    linked_sale = db.query(Sale).filter(Sale.quote_id == quote.id, Sale.customer_id == req.customer_id).first()
                    if linked_sale and linked_sale.status != SaleStatus.CANCELLED:
                        matched_sale_id = linked_sale.id
                elif not req.customer_po_number and not req.authorization_reference and not req.is_authorized:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Prestation facturable : devis accepté ou bon de commande client obligatoire pour lancer l'ordre de travail.",
                    )

            # Check customer PO / BC if provided
            if req.customer_po_number:
                po_str = str(req.customer_po_number).strip()
                if po_str:
                    sale = db.query(Sale).filter(Sale.reference == po_str).first()
                    if not sale and po_str.isdigit():
                        sale = db.query(Sale).filter(Sale.id == int(po_str)).first()
                    if sale:
                        if sale.customer_id != req.customer_id:
                            raise HTTPException(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail="Le bon de commande sélectionné n'appartient pas au client de cette demande.",
                            )
                        if sale.status == SaleStatus.CANCELLED:
                            raise HTTPException(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail="Le bon de commande client sélectionné est annulé.",
                            )
                        matched_sale_id = sale.id
                    req.is_authorized = True

            # Check authorization reference
            if req.authorization_reference and str(req.authorization_reference).strip():
                req.is_authorized = True

            # If still not authorized, reject with 400
            if not req.is_authorized:
                if req.quote_id:
                    quote = db.query(Quote).filter(Quote.id == req.quote_id).first()
                    if quote and quote.status != QuoteStatus.ACCEPTED:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Prestation facturable : devis accepté ou bon de commande client obligatoire pour lancer l'ordre de travail.",
                        )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Prestation facturable non autorisée : devis ou bon de commande client requis.",
                )

        # Generate codes
        int_code = InterventionService.generate_intervention_code(db)
        wo_code = InterventionService.generate_work_order_code(db)

        # Map financial status
        fin_status = FinancialStatus.PENDING
        if req.commercial_coverage == CommercialCoverage.UNDER_WARRANTY:
            fin_status = FinancialStatus.UNDER_WARRANTY
        elif req.commercial_coverage == CommercialCoverage.UNDER_CONTRACT:
            fin_status = FinancialStatus.UNDER_CONTRACT
        elif req.commercial_coverage == CommercialCoverage.NON_BILLABLE or req.request_origin == RequestOrigin.INTERNAL_REQUEST:
            fin_status = FinancialStatus.NON_BILLABLE
        elif req.commercial_coverage == CommercialCoverage.BILLABLE:
            fin_status = FinancialStatus.TO_INVOICE

        intervention = Intervention(
            intervention_code=int_code,
            work_order_code=wo_code,
            request_id=req.id,
            customer_id=req.customer_id,
            equipment_id=req.equipment_id,
            site=req.site_location,
            intervention_type=req.intervention_type,
            priority=req.urgency_level,
            date_start=datetime.now(timezone.utc),
            status=InterventionStatus.SCHEDULED,
            administrative_status=AdministrativeStatus.AUTHORIZED,
            execution_status=ExecutionStatus.UNSCHEDULED,
            technical_result=TechnicalResult.PENDING,
            report_status=ReportStatus.DRAFT,
            financial_status=fin_status,
            problem_description=f"Demande client ({req.request_number}) : {req.client_symptom}\n{req.problem_details or ''}".strip(),
            quote_id=req.quote_id,
            sale_id=matched_sale_id,
            created_by=user_id,
        )
        db.add(intervention)
        req.status = RequestStatus.IN_WORK_ORDER
        db.commit()
        db.refresh(intervention)
        return InterventionService.get_intervention_by_id(db, intervention.id)


# ----------------------------------------------------
# 4. INTERVENTION SERVICE (Ordres de Travail & Exécution SAV)
# ----------------------------------------------------
class InterventionService:
    @staticmethod
    def generate_intervention_code(db: Session) -> str:
        current_year = datetime.now(timezone.utc).year
        prefix = f"INT-{current_year}-"
        count = (
            db.query(func.count(Intervention.id))
            .filter(Intervention.intervention_code.like(f"{prefix}%"))
            .scalar()
            or 0
        )
        return f"{prefix}{count + 1:04d}"

    @staticmethod
    def generate_work_order_code(db: Session) -> str:
        current_year = datetime.now(timezone.utc).year
        prefix = f"OT-{current_year}-"
        count = (
            db.query(func.count(Intervention.id))
            .filter(Intervention.work_order_code.like(f"{prefix}%"))
            .scalar()
            or 0
        )
        return f"{prefix}{count + 1:04d}"

    @staticmethod
    def create_intervention(db: Session, user_id: int, data: InterventionCreate) -> Intervention:
        customer = db.query(BusinessPartner).filter(BusinessPartner.id == data.customer_id).first()
        if not customer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client introuvable")

        if data.equipment_id:
            equipment = db.query(Equipment).filter(Equipment.id == data.equipment_id).first()
            if not equipment:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instrument introuvable")

        if data.assigned_technician_id:
            tech = db.query(Employee).filter(Employee.id == data.assigned_technician_id).first()
            if not tech:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Technicien introuvable")

        if data.vehicle_id:
            veh = db.query(Vehicle).filter(Vehicle.id == data.vehicle_id).first()
            if not veh:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable")

        # Verify quote if provided
        if data.quote_id:
            quote = db.query(Quote).filter(Quote.id == data.quote_id).first()
            if quote and quote.status == QuoteStatus.REJECTED:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Le devis sélectionné est REFUSÉ. Impossible de planifier une intervention sans autorisation.",
                )

        int_code = data.intervention_code or InterventionService.generate_intervention_code(db)
        wo_code = data.work_order_code or InterventionService.generate_work_order_code(db)

        # Calculate parts
        parts_cost = float(data.parts_cost or 0.0)
        calculated_parts_cost = 0.0
        parts_to_create = []

        if data.parts:
            for p in data.parts:
                qty = float(p.quantity or 1.0)
                price = float(p.unit_price or 0.0)
                tax = float(p.tax_rate or 20.0)
                tot_ht = round(qty * price, 2)
                tot_ttc = round(tot_ht * (1.0 + tax / 100.0), 2)
                calculated_parts_cost += tot_ht
                parts_to_create.append(
                    InterventionPart(
                        product_id=p.product_id,
                        designation=p.designation,
                        quantity=qty,
                        unit_price=price,
                        tax_rate=tax,
                        total_ht=tot_ht,
                        total_ttc=tot_ttc,
                    )
                )
            parts_cost = calculated_parts_cost

        labor_cost = float(data.labor_cost or 0.0)
        travel_cost = float(data.travel_cost or 0.0)
        other_cost = float(data.other_cost or 0.0)
        total_cost = round(labor_cost + parts_cost + travel_cost + other_cost, 2)

        exec_status = ExecutionStatus.SCHEDULED if (data.scheduled_start or data.assigned_technician_id) else ExecutionStatus.UNSCHEDULED

        intervention = Intervention(
            intervention_code=int_code,
            work_order_code=wo_code,
            request_id=data.request_id,
            customer_id=data.customer_id,
            equipment_id=data.equipment_id,
            site=data.site,
            assigned_technician_id=data.assigned_technician_id,
            vehicle_id=data.vehicle_id,
            date_start=data.date_start or datetime.now(timezone.utc),
            date_end=data.date_end,
            scheduled_start=data.scheduled_start,
            scheduled_end=data.scheduled_end,
            actual_departure_time=data.actual_departure_time,
            actual_arrival_time=data.actual_arrival_time,
            actual_completion_time=data.actual_completion_time,
            travel_hours=data.travel_hours,
            work_hours=data.work_hours,
            intervention_type=data.intervention_type,
            priority=data.priority,
            status=data.status,
            administrative_status=data.administrative_status or AdministrativeStatus.AUTHORIZED,
            execution_status=exec_status,
            technical_result=data.technical_result or TechnicalResult.PENDING,
            report_status=data.report_status or ReportStatus.DRAFT,
            financial_status=data.financial_status or FinancialStatus.PENDING,
            problem_description=data.problem_description,
            initial_visual_condition=data.initial_visual_condition,
            initial_sealings_condition=data.initial_sealings_condition,
            initial_zero_condition=data.initial_zero_condition,
            diagnosis=data.diagnosis,
            controls_performed=data.controls_performed,
            root_cause_identified=data.root_cause_identified,
            unverified_hypotheses=data.unverified_hypotheses,
            work_performed=data.work_performed,
            adjustments_made=data.adjustments_made,
            tools_and_standards_used=data.tools_and_standards_used,
            metrological_test_conditions=data.metrological_test_conditions,
            standard_weights_details=data.standard_weights_details,
            metrological_tests_data=data.metrological_tests_data,
            metrological_conformity=data.metrological_conformity or MetrologicalConformity.NON_APPLICABLE,
            observations=data.observations,
            recommendations=data.recommendations,
            commissioning_decision=data.commissioning_decision or CommissioningDecision.PENDING,
            commissioning_notes=data.commissioning_notes,
            next_steps=data.next_steps,
            subsequent_actions_required=data.subsequent_actions_required,
            next_maintenance_date=data.next_maintenance_date,
            next_maintenance_mileage=data.next_maintenance_mileage,
            labor_cost=labor_cost,
            parts_cost=parts_cost,
            travel_cost=travel_cost,
            other_cost=other_cost,
            total_cost=total_cost,
            quote_id=data.quote_id,
            sale_id=data.sale_id,
            invoice_id=data.invoice_id,
            technician_signature=data.technician_signature,
            client_signatory_name=data.client_signatory_name,
            client_signed_at=data.client_signed_at,
            client_signature_data=data.client_signature_data,
            created_by=user_id,
            notes=data.notes,
        )

        db.add(intervention)
        db.flush()

        if data.tasks:
            for idx, t in enumerate(data.tasks):
                task = InterventionTask(
                    intervention_id=intervention.id,
                    description=t.description,
                    status=t.status or TaskStatus.PENDING,
                    notes=t.notes,
                    completed_at=t.completed_at,
                    order_index=t.order_index if t.order_index is not None else idx,
                )
                db.add(task)

        for part in parts_to_create:
            part.intervention_id = intervention.id
            db.add(part)

        db.commit()
        return InterventionService.get_intervention_by_id(db, intervention.id)

    @staticmethod
    def get_interventions(
        db: Session,
        customer_id: Optional[int] = None,
        equipment_id: Optional[int] = None,
        technician_id: Optional[int] = None,
        vehicle_id: Optional[int] = None,
        intervention_type: Optional[str] = None,
        intervention_status: Optional[str] = None,
        administrative_status: Optional[str] = None,
        execution_status: Optional[str] = None,
        technical_result: Optional[str] = None,
        report_status: Optional[str] = None,
        financial_status: Optional[str] = None,
        priority: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        year: Optional[int] = None,
        month: Optional[int] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Intervention]:
        query = db.query(Intervention).options(
            joinedload(Intervention.customer),
            joinedload(Intervention.equipment),
            joinedload(Intervention.technician),
            joinedload(Intervention.vehicle),
            joinedload(Intervention.quote),
            selectinload(Intervention.tasks),
            selectinload(Intervention.parts).joinedload(InterventionPart.product),
        )

        if customer_id:
            query = query.filter(Intervention.customer_id == customer_id)
        if equipment_id:
            query = query.filter(Intervention.equipment_id == equipment_id)
        if technician_id:
            query = query.filter(Intervention.assigned_technician_id == technician_id)
        if vehicle_id:
            query = query.filter(Intervention.vehicle_id == vehicle_id)

        if intervention_type:
            try:
                query = query.filter(Intervention.intervention_type == InterventionType(intervention_type))
            except ValueError:
                pass
        if intervention_status:
            try:
                query = query.filter(Intervention.status == InterventionStatus(intervention_status))
            except ValueError:
                pass
        if administrative_status:
            try:
                query = query.filter(Intervention.administrative_status == AdministrativeStatus(administrative_status))
            except ValueError:
                pass
        if execution_status:
            try:
                query = query.filter(Intervention.execution_status == ExecutionStatus(execution_status))
            except ValueError:
                pass
        if technical_result:
            try:
                query = query.filter(Intervention.technical_result == TechnicalResult(technical_result))
            except ValueError:
                pass
        if report_status:
            try:
                query = query.filter(Intervention.report_status == ReportStatus(report_status))
            except ValueError:
                pass
        if financial_status:
            try:
                query = query.filter(Intervention.financial_status == FinancialStatus(financial_status))
            except ValueError:
                pass
        if priority:
            try:
                query = query.filter(Intervention.priority == InterventionPriority(priority))
            except ValueError:
                pass

        if date_from:
            query = query.filter(Intervention.date_start >= date_from)
        if date_to:
            query = query.filter(Intervention.date_start <= date_to)
        if year:
            query = query.filter(extract("year", Intervention.date_start) == year)
        if month:
            query = query.filter(extract("month", Intervention.date_start) == month)

        if search:
            search_filter = f"%{search}%"
            query = query.filter(
                or_(
                    Intervention.intervention_code.ilike(search_filter),
                    Intervention.work_order_code.ilike(search_filter),
                    Intervention.site.ilike(search_filter),
                    Intervention.problem_description.ilike(search_filter),
                    Intervention.diagnosis.ilike(search_filter),
                    Intervention.work_performed.ilike(search_filter),
                )
            )

        return query.order_by(Intervention.date_start.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def get_intervention_by_id(db: Session, intervention_id: int) -> Intervention:
        intervention = (
            db.query(Intervention)
            .options(
                joinedload(Intervention.customer),
                joinedload(Intervention.equipment),
                joinedload(Intervention.technician),
                joinedload(Intervention.vehicle),
                joinedload(Intervention.creator),
                joinedload(Intervention.validator),
                joinedload(Intervention.quote),
                selectinload(Intervention.tasks),
                selectinload(Intervention.parts).joinedload(InterventionPart.product),
            )
            .filter(Intervention.id == intervention_id)
            .first()
        )
        if not intervention:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Intervention avec ID {intervention_id} introuvable",
            )
        return intervention

    @staticmethod
    def recalculate_intervention_costs(db: Session, intervention: Intervention) -> None:
        parts_total = sum(float(p.total_ht or 0.0) for p in intervention.parts)
        intervention.parts_cost = round(parts_total, 2)
        intervention.total_cost = round(
            float(intervention.labor_cost or 0.0)
            + intervention.parts_cost
            + float(intervention.travel_cost or 0.0)
            + float(intervention.other_cost or 0.0),
            2,
        )

    @staticmethod
    def update_intervention(db: Session, intervention_id: int, data: InterventionUpdate) -> Intervention:
        intervention = InterventionService.get_intervention_by_id(db, intervention_id)
        if intervention.is_locked:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ce rapport d'intervention est VALIDÉ et verrouillé. Modification directe interdite.",
            )

        update_data = data.model_dump(exclude_unset=True)
        tasks_data = update_data.pop("tasks", None)
        parts_data = update_data.pop("parts", None)

        if "assigned_technician_id" in update_data and update_data["assigned_technician_id"] is not None:
            technician = db.query(Employee).filter(Employee.id == update_data["assigned_technician_id"]).first()
            if not technician:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Technicien introuvable")

        if "vehicle_id" in update_data and update_data["vehicle_id"] is not None:
            veh = db.query(Vehicle).filter(Vehicle.id == update_data["vehicle_id"]).first()
            if not veh:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable")

        # Commercial quote validation
        if "quote_id" in update_data and update_data["quote_id"] is not None:
            quote = db.query(Quote).filter(Quote.id == update_data["quote_id"]).first()
            if quote and quote.status == QuoteStatus.REJECTED:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Le devis associé est REFUSÉ. Autorisation requise pour continuer.",
                )

        # Business validation: Final technical result and commissioning decision required when completing execution or submitting report
        target_execution_status = update_data.get("execution_status", intervention.execution_status)
        target_report_status = update_data.get("report_status", intervention.report_status)
        target_technical_result = update_data.get("technical_result", intervention.technical_result)
        target_commissioning_decision = update_data.get("commissioning_decision", intervention.commissioning_decision)
        target_work_performed = update_data.get("work_performed", intervention.work_performed)

        if target_execution_status == ExecutionStatus.COMPLETED or target_report_status == ReportStatus.PENDING_VALIDATION:
            if not target_work_performed or not str(target_work_performed).strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Phase C : Veuillez renseigner le détail des opérations réalisées pour terminer l'intervention.",
                )
            if not target_technical_result or target_technical_result == TechnicalResult.PENDING:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Phase E : Le résultat technique final doit être explicite.",
                )
            if not target_commissioning_decision or target_commissioning_decision == CommissioningDecision.PENDING:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Phase E : La décision de remise en service doit être explicite.",
                )

        for key, value in update_data.items():
            setattr(intervention, key, value)

        if tasks_data is not None:
            intervention.tasks.clear()
            for idx, t in enumerate(tasks_data):
                task = InterventionTask(
                    intervention_id=intervention.id,
                    description=t["description"],
                    status=t.get("status", TaskStatus.PENDING),
                    notes=t.get("notes"),
                    completed_at=t.get("completed_at"),
                    order_index=t.get("order_index", idx),
                )
                db.add(task)

        if parts_data is not None:
            intervention.parts.clear()
            for p in parts_data:
                qty = float(p.get("quantity", 1.0))
                price = float(p.get("unit_price", 0.0))
                tax = float(p.get("tax_rate", 20.0))
                tot_ht = round(qty * price, 2)
                tot_ttc = round(tot_ht * (1.0 + tax / 100.0), 2)
                part = InterventionPart(
                    intervention_id=intervention.id,
                    product_id=p.get("product_id"),
                    designation=p["designation"],
                    quantity=qty,
                    unit_price=price,
                    tax_rate=tax,
                    total_ht=tot_ht,
                    total_ttc=tot_ttc,
                )
                db.add(part)

        InterventionService.recalculate_intervention_costs(db, intervention)
        db.commit()
        db.refresh(intervention)
        return InterventionService.get_intervention_by_id(db, intervention.id)

    @staticmethod
    def plan_intervention(db: Session, intervention_id: int, data: InterventionPlanCreate) -> Intervention:
        """Assign technician, vehicle, scheduled times and set execution status to SCHEDULED."""
        intervention = InterventionService.get_intervention_by_id(db, intervention_id)
        if intervention.is_locked:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Intervention verrouillée")

        technician = db.query(Employee).filter(Employee.id == data.assigned_technician_id).first()
        if not technician:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Technicien introuvable")

        if data.vehicle_id:
            veh = db.query(Vehicle).filter(Vehicle.id == data.vehicle_id).first()
            if not veh:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable")
            intervention.vehicle_id = data.vehicle_id

        intervention.assigned_technician_id = data.assigned_technician_id
        intervention.scheduled_start = data.scheduled_start
        intervention.scheduled_end = data.scheduled_end
        intervention.execution_status = ExecutionStatus.SCHEDULED
        intervention.status = InterventionStatus.SCHEDULED
        if data.instructions:
            intervention.notes = f"{intervention.notes or ''}\nInstructions planification : {data.instructions}".strip()

        db.commit()
        db.refresh(intervention)
        return InterventionService.get_intervention_by_id(db, intervention.id)

    @staticmethod
    def validate_report(db: Session, user_id: int, intervention_id: int, data: InterventionValidationUpdate) -> Intervention:
        """SAV / Technical manager validation of the completed technical report."""
        intervention = InterventionService.get_intervention_by_id(db, intervention_id)

        # Check that operations and conclusion are filled
        if not intervention.work_performed or not str(intervention.work_performed).strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Impossible de valider le rapport : le descriptif des travaux réalisés est vide.",
            )
        if not intervention.technical_result or intervention.technical_result == TechnicalResult.PENDING:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phase E : Le résultat technique final doit être explicite.",
            )
        if not intervention.commissioning_decision or intervention.commissioning_decision == CommissioningDecision.PENDING:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phase E : La décision de remise en service doit être explicite.",
            )

        if data.approved:
            intervention.report_status = ReportStatus.VALIDATED
            intervention.validated_by_id = user_id
            intervention.validated_at = datetime.now(timezone.utc)
            intervention.validation_notes = data.validation_notes
            intervention.is_locked = True
        else:
            intervention.report_status = ReportStatus.REJECTED
            intervention.validation_notes = data.validation_notes
            intervention.is_locked = False

        db.commit()
        db.refresh(intervention)
        return InterventionService.get_intervention_by_id(db, intervention.id)

    @staticmethod
    def close_intervention(db: Session, user_id: int, intervention_id: int, data: InterventionClosureUpdate) -> Intervention:
        """Administrative and financial closure with thorough compliance checks."""
        intervention = InterventionService.get_intervention_by_id(db, intervention_id)

        # 1. Verification of technical report validation
        if intervention.report_status != ReportStatus.VALIDATED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Clôture impossible : le rapport technique doit être préalablement VALIDÉ par le responsable technique.",
            )

        # 2. Check commercial coverage & billing
        if data.financial_status == FinancialStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Clôture impossible : le statut financier doit être déterminé (Sous garantie, Sous contrat, À facturer ou Facturé).",
            )

        if data.invoice_id:
            inv = db.query(Invoice).filter(Invoice.id == data.invoice_id).first()
            if not inv:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Facture liée introuvable")
            intervention.invoice_id = data.invoice_id
            data.financial_status = FinancialStatus.INVOICED

        intervention.financial_status = data.financial_status
        intervention.administrative_status = AdministrativeStatus.CLOSED
        intervention.status = InterventionStatus.COMPLETED
        intervention.closed_by_id = user_id
        intervention.closed_at = datetime.now(timezone.utc)
        intervention.closure_notes = data.closure_notes
        intervention.is_locked = True

        # 3. Update Equipment History & Preventive dead-line
        if intervention.equipment:
            intervention.equipment.last_verification_date = intervention.date_end or datetime.now(timezone.utc)
            if intervention.next_maintenance_date:
                intervention.equipment.next_verification_date = intervention.next_maintenance_date

            # If equipment had issue and was repaired/tested or maintenance done
            if intervention.technical_result in (TechnicalResult.REPAIRED_TESTED, TechnicalResult.MAINTENANCE_DONE):
                if intervention.commissioning_decision == CommissioningDecision.AUTHORIZED:
                    intervention.equipment.status = EquipmentStatus.OPERATIONAL

        db.commit()
        db.refresh(intervention)
        return InterventionService.get_intervention_by_id(db, intervention.id)

    @staticmethod
    def update_intervention_status(db: Session, intervention_id: int, data: InterventionStatusUpdate) -> Intervention:
        """Legacy status update endpoint preserved for backward compatibility."""
        intervention = InterventionService.get_intervention_by_id(db, intervention_id)
        if intervention.is_locked:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Intervention verrouillée")

        intervention.status = data.status
        if data.date_end is not None:
            intervention.date_end = data.date_end
        elif data.status == InterventionStatus.COMPLETED and not intervention.date_end:
            intervention.date_end = datetime.now(timezone.utc)
            intervention.execution_status = ExecutionStatus.COMPLETED

        if data.observations is not None:
            intervention.observations = data.observations
        if data.work_performed is not None:
            intervention.work_performed = data.work_performed

        db.commit()
        db.refresh(intervention)
        return InterventionService.get_intervention_by_id(db, intervention.id)

    @staticmethod
    def delete_intervention(db: Session, intervention_id: int) -> bool:
        intervention = InterventionService.get_intervention_by_id(db, intervention_id)
        if intervention.is_locked:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Impossible de supprimer une intervention validée et verrouillée.")
        db.delete(intervention)
        db.commit()
        return True

    # ----------------------------------------------------
    # TASK OPERATIONS
    # ----------------------------------------------------
    @staticmethod
    def add_task(db: Session, intervention_id: int, data: InterventionTaskCreate) -> InterventionTask:
        intervention = InterventionService.get_intervention_by_id(db, intervention_id)
        if intervention.is_locked:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Intervention verrouillée")

        task = InterventionTask(
            intervention_id=intervention.id,
            description=data.description,
            status=data.status,
            notes=data.notes,
            completed_at=data.completed_at,
            order_index=data.order_index,
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        return task

    @staticmethod
    def update_task(db: Session, task_id: int, data: InterventionTaskUpdate) -> InterventionTask:
        task = db.query(InterventionTask).filter(InterventionTask.id == task_id).first()
        if not task:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tâche introuvable")

        if task.intervention and task.intervention.is_locked:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Intervention verrouillée")

        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(task, key, value)

        if task.status == TaskStatus.COMPLETED and not task.completed_at:
            task.completed_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(task)
        return task

    @staticmethod
    def delete_task(db: Session, task_id: int) -> bool:
        task = db.query(InterventionTask).filter(InterventionTask.id == task_id).first()
        if not task:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tâche introuvable")
        if task.intervention and task.intervention.is_locked:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Intervention verrouillée")
        db.delete(task)
        db.commit()
        return True

    # ----------------------------------------------------
    # PART OPERATIONS
    # ----------------------------------------------------
    @staticmethod
    def add_part(db: Session, intervention_id: int, data: InterventionPartCreate) -> InterventionPart:
        intervention = InterventionService.get_intervention_by_id(db, intervention_id)
        if intervention.is_locked:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Intervention verrouillée")

        qty = float(data.quantity or 1.0)
        price = float(data.unit_price or 0.0)
        tax = float(data.tax_rate or 20.0)
        tot_ht = round(qty * price, 2)
        tot_ttc = round(tot_ht * (1.0 + tax / 100.0), 2)

        part = InterventionPart(
            intervention_id=intervention.id,
            product_id=data.product_id,
            designation=data.designation,
            quantity=qty,
            unit_price=price,
            tax_rate=tax,
            total_ht=tot_ht,
            total_ttc=tot_ttc,
        )
        db.add(part)
        db.flush()

        InterventionService.recalculate_intervention_costs(db, intervention)
        db.commit()
        db.refresh(part)
        return part

    @staticmethod
    def update_part(db: Session, part_id: int, data: InterventionPartUpdate) -> InterventionPart:
        part = db.query(InterventionPart).filter(InterventionPart.id == part_id).first()
        if not part:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pièce introuvable")

        if part.intervention and part.intervention.is_locked:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Intervention verrouillée")

        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(part, key, value)

        qty = float(part.quantity or 1.0)
        price = float(part.unit_price or 0.0)
        tax = float(part.tax_rate or 20.0)
        part.total_ht = round(qty * price, 2)
        part.total_ttc = round(part.total_ht * (1.0 + tax / 100.0), 2)

        intervention = InterventionService.get_intervention_by_id(db, part.intervention_id)
        InterventionService.recalculate_intervention_costs(db, intervention)

        db.commit()
        db.refresh(part)
        return part

    @staticmethod
    def delete_part(db: Session, part_id: int) -> bool:
        part = db.query(InterventionPart).filter(InterventionPart.id == part_id).first()
        if not part:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pièce introuvable")
        if part.intervention and part.intervention.is_locked:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Intervention verrouillée")
        intervention_id = part.intervention_id
        db.delete(part)
        db.flush()

        intervention = db.query(Intervention).filter(Intervention.id == intervention_id).first()
        if intervention:
            InterventionService.recalculate_intervention_costs(db, intervention)

        db.commit()
        return True

    # ----------------------------------------------------
    # MAINTENANCE / SAV DASHBOARD STATS
    # ----------------------------------------------------
    @staticmethod
    def get_maintenance_stats(
        db: Session, year: Optional[int] = None, month: Optional[int] = None
    ) -> MaintenanceStatsResponse:
        now = datetime.now(timezone.utc)
        current_year = year or now.year
        current_month = month or now.month

        # Month count
        month_query = db.query(Intervention).filter(
            extract("year", Intervention.date_start) == current_year,
            extract("month", Intervention.date_start) == current_month,
        )
        interventions_month = month_query.count()

        # Monthly costs
        monthly_cost = db.query(func.coalesce(func.sum(Intervention.total_cost), 0.0)).filter(
            extract("year", Intervention.date_start) == current_year,
            extract("month", Intervention.date_start) == current_month,
        ).scalar() or 0.0

        # Annual costs
        annual_cost = db.query(func.coalesce(func.sum(Intervention.total_cost), 0.0)).filter(
            extract("year", Intervention.date_start) == current_year,
        ).scalar() or 0.0

        # Status counts
        in_progress_count = db.query(Intervention).filter(
            or_(
                Intervention.execution_status == ExecutionStatus.IN_PROGRESS,
                Intervention.status == InterventionStatus.IN_PROGRESS,
            )
        ).count()

        completed_count = db.query(Intervention).filter(
            or_(
                Intervention.administrative_status == AdministrativeStatus.CLOSED,
                Intervention.status == InterventionStatus.COMPLETED,
            )
        ).count()

        scheduled_count = db.query(Intervention).filter(
            or_(
                Intervention.execution_status == ExecutionStatus.SCHEDULED,
                Intervention.status == InterventionStatus.SCHEDULED,
            )
        ).count()

        urgent_count = db.query(Intervention).filter(
            Intervention.priority.in_([InterventionPriority.HIGH, InterventionPriority.CRITICAL]),
            Intervention.status.notin_([InterventionStatus.COMPLETED, InterventionStatus.CANCELLED]),
        ).count()

        equipment_count = db.query(Equipment).count()
        ipfna_count = db.query(Equipment).filter(Equipment.instrument_category == InstrumentCategory.IPFNA).count()
        ipfa_count = db.query(Equipment).filter(Equipment.instrument_category == InstrumentCategory.IPFA).count()

        # Extended SAV KPIs
        open_requests_count = db.query(InterventionRequest).filter(
            InterventionRequest.status.in_([RequestStatus.RECEIVED, RequestStatus.QUALIFIED])
        ).count()

        pending_validation_reports_count = db.query(Intervention).filter(
            Intervention.report_status == ReportStatus.PENDING_VALIDATION
        ).count()

        waiting_parts_count = db.query(Intervention).filter(
            Intervention.technical_result == TechnicalResult.WAITING_PARTS
        ).count()

        to_invoice_count = db.query(Intervention).filter(
            Intervention.financial_status == FinancialStatus.TO_INVOICE
        ).count()

        active_contracts_count = db.query(MaintenanceContract).filter(
            MaintenanceContract.status == ContractStatus.ACTIVE
        ).count()

        # Upcoming maintenance approaching (within next 30 days)
        thirty_days_ahead = now + timedelta(days=30)
        upcoming_count = db.query(Equipment).filter(
            Equipment.next_verification_date.isnot(None),
            Equipment.next_verification_date >= now,
            Equipment.next_verification_date <= thirty_days_ahead,
        ).count()

        return MaintenanceStatsResponse(
            interventions_month=interventions_month,
            in_progress_count=in_progress_count,
            completed_count=completed_count,
            urgent_count=urgent_count,
            scheduled_count=scheduled_count,
            equipment_count=equipment_count,
            monthly_cost=round(float(monthly_cost), 2),
            annual_cost=round(float(annual_cost), 2),
            upcoming_maintenance_equipment_count=upcoming_count,
            open_requests_count=open_requests_count,
            pending_validation_reports_count=pending_validation_reports_count,
            waiting_parts_count=waiting_parts_count,
            to_invoice_count=to_invoice_count,
            active_contracts_count=active_contracts_count,
            ipfna_count=ipfna_count,
            ipfa_count=ipfa_count,
        )
