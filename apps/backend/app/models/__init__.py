from app.models.associations import role_permissions, user_roles
from app.models.permission_model import Permission
from app.models.role_model import Role
from app.models.user_model import User
from app.models.session_model import UserSession
from app.models.notification_model import Notification
from app.models.category_model import Category
from app.models.product_type_model import ProductType
from app.models.brand_model import Brand
from app.models.unit_model import Unit
from app.models.product_model import Product
from app.models.partner_model import BusinessPartner, PartnerContact, PartnerAddress, PartnerType
from app.models.purchase_model import PurchaseOrder, PurchaseOrderItem, PurchaseReceipt, PurchaseReceiptItem, PurchaseOrderStatus, PurchaseReceiptStatus
from app.models.sale_model import Sale, SaleItem, SaleStatus
from app.models.quote_model import Quote, QuoteItem, QuoteStatus
from app.models.delivery_note_model import DeliveryNote, DeliveryNoteItem, DeliveryNoteStatus
from app.models.invoice_model import Invoice, InvoiceItem, InvoiceStatus, InvoiceType
from app.models.credit_note_model import CreditNote, CreditNoteItem, CreditNoteReason, CreditNoteStatus, CreditNoteType
from app.models.employee_model import Employee
from app.models.vehicle_model import (
    Vehicle, VehicleMaintenance, FuelLog, FuelType, VehicleStatus, MaintenanceType,
    OdometerReading, OdometerSource,
    VehicleMaintenanceCatalog, VehicleMaintenancePlan,
    VehicleMaintenanceOperation, VehicleMaintenancePart,
    OperationStatus, MaintenanceAlertStatus,
    VehicleMedia, VehicleMediaType,
)
from app.models.expense_model import ExpenseCategory, RecurringExpense, Expense, RecurringExpenseFrequency, ExpenseStatus
from app.models.audit_log_model import AuditLog
from app.models.payment_model import Payment
from app.models.stock_model import (
    Warehouse,
    WarehouseType,
    StockBalance,
    StockMovement,
    StockMovementType,
    StockReservation,
    StockReservationStatus,
    InventorySession,
    InventorySessionStatus,
    InventoryItem,
)

from app.models.maintenance_model import (
    Equipment,
    EquipmentType,
    EquipmentStatus,
    InstrumentCategory,
    AccuracyClass,
    Intervention,
    InterventionType,
    InterventionPriority,
    InterventionStatus,
    InterventionTask,
    TaskStatus,
    InterventionPart,
    InterventionRequest,
    MaintenanceContract,
    RequestOrigin,
    RequestStatus,
    CommercialCoverage,
    AdministrativeStatus,
    ExecutionStatus,
    TechnicalResult,
    ReportStatus,
    FinancialStatus,
    CommissioningDecision,
    MetrologicalConformity,
    ContractType,
    ContractStatus,
)
from app.models.attachment_model import Attachment
from app.models.licensing_state_model import erp_licensing_state  # noqa: F401  (licensing R2)
from app.models.planning_model import (
    PlanningCategory,
    PlanningEvent,
    PlanningPriority,
    PlanningRule,
    PlanningStatus,
)

__all__ = [
    "Permission",
    "Role",
    "User",
    "UserSession",
    "Notification",
    "Category",
    "ProductType",
    "Brand",
    "Unit",
    "Product",
    "BusinessPartner",
    "PartnerContact",
    "PartnerAddress",
    "PartnerType",
    "PurchaseOrder",
    "PurchaseOrderItem",
    "PurchaseReceipt",
    "PurchaseReceiptItem",
    "PurchaseOrderStatus",
    "PurchaseReceiptStatus",
    "Sale",
    "SaleItem",
    "SaleStatus",
    "Quote",
    "QuoteItem",
    "QuoteStatus",
    "DeliveryNote",
    "DeliveryNoteItem",
    "DeliveryNoteStatus",
    "Invoice",
    "InvoiceItem",
    "InvoiceStatus",
    "InvoiceType",
    "CreditNote",
    "CreditNoteItem",
    "CreditNoteReason",
    "CreditNoteStatus",
    "Employee",
    "Vehicle",
    "VehicleMaintenance",
    "FuelLog",
    "FuelType",
    "VehicleStatus",
    "MaintenanceType",
    "OdometerReading",
    "OdometerSource",
    "VehicleMaintenanceCatalog",
    "VehicleMaintenancePlan",
    "VehicleMaintenanceOperation",
    "VehicleMaintenancePart",
    "OperationStatus",
    "MaintenanceAlertStatus",
    "VehicleMedia",
    "VehicleMediaType",
    "ExpenseCategory",
    "RecurringExpense",
    "Expense",
    "RecurringExpenseFrequency",
    "ExpenseStatus",
    "AuditLog",
    "Payment",
    "Warehouse",
    "WarehouseType",
    "StockBalance",
    "StockMovement",
    "StockMovementType",
    "StockReservation",
    "StockReservationStatus",
    "InventorySession",
    "InventorySessionStatus",
    "InventoryItem",
    "Equipment",
    "EquipmentType",
    "EquipmentStatus",
    "InstrumentCategory",
    "AccuracyClass",
    "Intervention",
    "InterventionType",
    "InterventionPriority",
    "InterventionStatus",
    "InterventionTask",
    "TaskStatus",
    "InterventionPart",
    "InterventionRequest",
    "MaintenanceContract",
    "RequestOrigin",
    "RequestStatus",
    "CommercialCoverage",
    "AdministrativeStatus",
    "ExecutionStatus",
    "TechnicalResult",
    "ReportStatus",
    "FinancialStatus",
    "CommissioningDecision",
    "MetrologicalConformity",
    "ContractType",
    "ContractStatus",
    "Attachment",
    "PlanningCategory",
    "PlanningEvent",
    "PlanningPriority",
    "PlanningRule",
    "PlanningStatus",
]



