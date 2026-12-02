# Business Rules

## Inventory Management System for Retail Businesses

**Document owner:** Business Analysis (BA) team  
**Audience:** Frontend, Backend and Database developers  
**Source of truth:** BA documents supplied for the ISM project, especially *Functional & Non-functional Requirements* and *Problem Statement & Project Scope*.  
**Status:** Revised to reflect the BA-defined MVP. Rules BR-01 to BR-08 below are transcribed in meaning from the BA requirements. Additional implementation notes are labeled as clarifications/proposals and must not override BA decisions.

> **MVP scope notice:** This project version covers inventory management, direct goods receipts, stock issues, supplier master data, stock count/adjustment, reporting, user access and audit logs. Purchase requisitions, Purchase Orders, PO approval/rejection, and a Purchasing Staff role are out of scope for this MVP and belong to future enhancements. Do not implement PO business rules in this version.

## 1. Roles

| Code | Role | Scope |
|---|---|---|
| `WH` | Warehouse Staff | Receive goods, record sales and other issues, view stock/movements, perform stock count; adjustment only when permission is granted |
| `MGR` | Manager | Monitor stock and reports, manage master data, adjust stock after count when authorized |
| `ADM` | System Administrator | Manage user accounts and permissions; access audit log according to RBAC |

Supplier is a master-data entity, not a system user. Customer, buyer, Purchasing Staff and department/requester roles are not included in this MVP.

## 2. Official BA Business Rules

| ID | Business rule | Backend enforcement / implementation note |
|---|---|---|
| BR-01 | Inventory quantity changes only through a Goods Receipt, Stock Issue or Stock Adjustment document. | Do not allow a product form or generic API to directly overwrite stock quantity. Every stock change must create a corresponding movement record. |
| BR-02 | A confirmed Goods Receipt or Stock Issue cannot be deleted. If it is incorrect, create an adjustment document. | Preserve the original transaction and its audit history. The BA wording explicitly names receipt/issue; apply the same immutable-history principle to confirmed adjustments unless BA specifies otherwise. |
| BR-03 | Stock Issue quantity cannot exceed the currently available stock. | Validate availability on the server at confirmation time, not only when the form is opened. Reject the transaction if it would make stock negative. |
| BR-04 | Stock Adjustment requires a reason, must be performed by a role with permission, and must be recorded in the audit log. | Check authorization on the server; save actor, timestamp, reason and before/after quantity. |
| BR-05 | A Stock Issue whose type is not `SALE` must include a reason. | Applies to `DAMAGED_EXPIRED`, `INTERNAL_USE` and `OTHER`; reject blank reason. |
| BR-06 | Sales recording stores quantity only; customer information is not stored. | Selling price is optional according to the BA functional requirement. Do not create customer records or customer foreign keys for sales. |
| BR-07 | A Goods Receipt requires a supplier, a warehouse, and at least one line with quantity greater than zero. | Validate all required references and at least one valid line before confirmation. |
| BR-08 | A product or supplier with transaction history may only be deactivated; it must not be deleted. | Keep historical references resolvable. Hide inactive records from normal selection where appropriate, but retain them for history/reporting. |

## 3. Product and master-data rules

| ID | Rule | Notes |
|---|---|---|
| BR-MD01 | Each product must have a unique SKU. | BA requirement FR-014; Backend must reject duplicate SKU values. |
| BR-MD02 | Product master data includes SKU, product name, category, base unit and minimum stock level. | BA requirement FR-010. Confirm any additional mandatory fields with BA. |
| BR-MD03 | Product status and stock status are different concepts. | Product status indicates whether the product is active; stock status is derived from inventory quantity and minimum stock. |
| BR-MD04 | Supplier is basic master data used when recording a Goods Receipt, not a login account. | Do not implement supplier authentication. |
| BR-MD05 | Supplier details include basic name/contact/address information as agreed by the team. | Supplier price history is a future enhancement. |
| BR-MD06 | MVP uses one base unit of measure per product. | Multiple-unit conversion (e.g. carton-to-piece) is a future enhancement unless BA changes scope. |
| BR-MD07 | Stock is tracked separately for each warehouse. | Inter-warehouse transfer is not part of MVP. |
| BR-MD08 | A category, product, supplier or warehouse referenced by historical transactions must not be physically removed in a way that breaks history. | Deactivation/restriction is the proposed safe implementation; confirm category/warehouse deletion policy with BA. |

## 4. Goods Receipt rules

1. Warehouse Staff creates a Goods Receipt directly from a supplier; no Purchase Order is required or referenced.
2. A receipt contains supplier, warehouse, receipt date and one or more product lines with quantity and purchase price.
3. Each received quantity must be greater than zero.
4. A draft/unconfirmed receipt must not increase inventory.
5. Inventory increases only when the receipt is successfully confirmed.
6. Confirmation must update the warehouse stock balance and create corresponding stock movement records together.
7. Receipt history must be searchable by date, supplier and product (FR-041).
8. Recording shortage, excess or damaged goods with notes is a Should Have requirement (FR-042). The exact accepted-quantity policy must be confirmed with BA; do not assume how ordered/delivered/accepted quantities are reconciled because there is no PO in MVP.
9. A confirmed receipt cannot be deleted (BR-02). Corrections must be handled through an adjustment document.

## 5. Stock Issue rules

1. Warehouse Staff records stock issues using one of these types:
   - `SALE`
   - `DAMAGED_EXPIRED`
   - `INTERNAL_USE`
   - `OTHER`
2. One Stock Issue document may contain multiple product lines.
3. For `SALE`, record issue date, warehouse, product and quantity. Selling price is optional; customer information must not be stored.
4. For `DAMAGED_EXPIRED`, `INTERNAL_USE` and `OTHER`, a reason is mandatory (BR-05).
5. Each issue quantity must be greater than zero.
6. The system must reject an issue that exceeds the available quantity (BR-03).
7. A draft/unconfirmed issue must not decrease stock. Stock decreases when the issue is confirmed.
8. Confirmation must atomically update inventory and create movement records.
9. Confirmed Stock Issues cannot be deleted (BR-02).
10. Sales may be entered as individual transactions. A quick-entry form is a Should Have requirement. Aggregated end-of-day sales entry is only a possible future/optional enhancement and is not assumed for MVP.

## 6. Inventory and stock-status rules

1. Inventory is tracked by product and warehouse.
2. Current quantity is the authoritative balance maintained by Backend; Frontend must not calculate and persist it independently.
3. The movement history records receipts, issues and adjustments for each product (FR-053).
4. Stock status values may be represented as `IN_STOCK`, `LOW_STOCK` and `OUT_OF_STOCK` for UI display. These are proposed API enum values, not literal BA-mandated codes.
5. Low-stock warning is triggered when quantity is below the product's minimum stock level (FR-054). BA must confirm whether equality (`quantity == minimum_stock`) is also considered low stock.
6. The system should update stock within 5 seconds after confirming a receipt or issue (NFR-003 proposed target).
7. Stock must never become negative (NFR-021 and BR-03).
8. The balance must reconcile with the total confirmed receipts, issues and adjustments for the product/warehouse.

## 7. Stock Count and Adjustment rules

1. Warehouse Staff can create a Stock Count to compare physical quantity with system quantity (FR-056, Should Have).
2. The system should preserve the system quantity at the time of count and the actual counted quantity for comparison.
3. An adjustment is made only after count/reconciliation and must include a reason (BR-04).
4. Only a role with the granted adjustment permission may perform/confirm the adjustment (FR-055).
5. Every adjustment must create an audit-log entry and stock movement record, including before/after quantities, actor, timestamp and reason.
6. The exact approval step (if any), who grants adjustment permission, and whether WH can submit but MGR must confirm are not fully specified. BA must decide; Backend must not invent a mandatory approval workflow.
7. Confirmed adjustment history should be retained; do not silently overwrite earlier movements.

## 8. Reporting and dashboard rules

The MVP reporting scope includes:

- Inventory report by product, category and warehouse.
- In-out-balance report for a selected period.
- Sales quantity report by day/week/month and by product.
- Goods Receipt report by supplier and time period (Should Have).
- Dashboard summary including low-stock items, today's sales quantity and recent Goods Receipts.
- Export report/receipt/issue data to Excel or CSV for accounting use.

The MVP does not calculate full inventory value or provide a full accounting system. Do not add stock valuation or PO status metrics to the dashboard.

## 9. User access and audit rules

1. All users must authenticate using an account and password (FR-001).
2. Only ADM can create, edit and lock user accounts (FR-002).
3. Access is controlled by role-based access control (RBAC) (FR-003).
4. Backend must enforce permissions for each operation. Frontend route guards and hidden buttons are usability measures only.
5. Audit log (Should Have) records important actions such as create, update, receipt, issue, adjustment and deactivation, including who performed the action, when, and before/after values where relevant (FR-070).
6. Ordinary users must not modify or delete audit logs (NFR-015).
7. In-app notifications should be available for low stock and stock adjustments (FR-071, Should Have).

## 10. Non-functional rules relevant to Backend

| ID | Requirement |
|---|---|
| NFR-001 | Normal operations respond within 3 seconds with up to 20 concurrent users (proposed target). |
| NFR-002 | Standard reports generate within 10 seconds for approximately 10,000 sample transactions (Should Have target). |
| NFR-003 | Inventory updates within 5 seconds after confirmed receipt/issue. |
| NFR-010 | Passwords are stored with secure hashing and salt. |
| NFR-011 | Session expires after inactivity (example 30 minutes; confirm). |
| NFR-012 | Authorization is checked server-side. |
| NFR-013 | Data is transmitted over HTTPS. |
| NFR-014 | Protect against SQL injection and XSS following OWASP guidance. |
| NFR-015 | Ordinary users cannot edit/delete audit logs. |
| NFR-020 | Receipt/issue operations are ACID; failure partway through must not leave stock inconsistent. |
| NFR-021 | Stock is non-negative and reconciles with receipts, issues and adjustments. |
| NFR-022 | Daily automated backup and a recovery procedure (Should Have). |

## 11. General validation and error handling

1. Required text fields must not be blank or whitespace-only.
2. IDs in requests must refer to existing and usable records.
3. Quantities must be positive for receipt/issue lines; adjustment delta must be valid and must not result in negative stock.
4. Validate all rules on Backend even if Frontend performs preliminary validation.
5. Return clear validation messages that Frontend can map to the relevant form fields.
6. Use a consistent date/time format (ISO 8601 is recommended); agree on timezone policy.
7. Use database transactions for stock confirmation and movement recording so that partial failure rolls back.

## 12. Explicitly out of scope / future enhancements

The following must not be implemented as MVP business rules or endpoints:

- Purchase requisitions, Purchase Orders, PO statuses, PO submission, approval/rejection and PO receiving.
- Purchasing Staff role or purchasing approval workflow.
- Customer management, CRM, customer-linked sales, and full POS.
- Full accounting and inventory valuation; only export data for accounting.
- Inter-warehouse transfers.
- Batch/lot and expiry-date tracking as a full feature.
- Barcode management/scanning and POS integration.
- Slow-moving stock reports if not selected for MVP.
- AI/ML demand forecasting, supplier portal, native mobile application.

These are marked Won't Have, Could Have or Future Enhancements in the BA scope document.

## 13. Items requiring BA confirmation

| Question | Why it matters | Owner | Status |
|---|---|---|---|
| Does low stock mean `quantity < minimum_stock` or `quantity <= minimum_stock`? | Alert and stock-status logic | BA | Pending |
| Are quantities integer-only or can they be fractional? | DB numeric types and form validation | BA | Pending |
| Is product category mandatory? | Product create/update validation | BA | Confirm against final interview outcome |
| Can a product be associated with multiple suppliers, or is supplier selected only on each receipt? | Data model and product form | BA + Backend | Pending |
| Who can create/edit/deactivate product and supplier records exactly? | RBAC implementation | BA | Use approved RBAC matrix; clarify ambiguity |
| Which WH/MGR users may perform stock adjustment? | Authorization | BA | Permission-based; exact grants pending |
| Does adjustment require manager confirmation or only permission? | Workflow and API state | BA | Pending; do not assume approval workflow |
| How are opening stock balances imported/recorded? | Initial data setup | BA + Backend | Pending |
| How many warehouses are assumed and who manages them? | Warehouse master data | BA + Backend | Pending |
| How are short, excess and damaged deliveries recorded/accepted? | Goods Receipt line design | BA + Backend | Pending; FR-042 is Should Have |
| What currency and decimal precision apply to purchase price and optional selling price? | Data types and display | BA | Pending |
| What session expiration and authentication mechanism will be used? | Login/security implementation | Backend | Pending |

## 14. Change log

| Version | Date | Change | Approval |
|---|---|---|---|
| 0.1 | 2026-12-02 | Initial proposed rules included inventory and PO workflow | Pending |
| 0.2 | 2026-12-02 | Rewritten to align with BA MVP; removed PO/purchasing rules; added BR-01 to BR-08 and direct receipt/issue/count/adjustment rules | BA review required |
