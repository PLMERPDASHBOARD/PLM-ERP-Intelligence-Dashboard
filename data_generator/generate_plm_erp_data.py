
import pandas as pd
from pathlib import Path

# =====================================================
# PLM-ERP INTELLIGENCE DASHBOARD
# Reproducible synthetic manufacturing dataset
# =====================================================

OUTPUT = Path("datasets")
OUTPUT.mkdir(parents=True, exist_ok=True)

# -----------------------------------------------------
# 1. PRODUCT MASTER
# -----------------------------------------------------

products = pd.DataFrame([
    ["PROD-001", "Industrial Gearbox", "Power Transmission"],
    ["PROD-002", "Hydraulic Pump", "Fluid Power"],
    ["PROD-003", "Conveyor Assembly", "Material Handling"],
], columns=["product_id", "product_name", "product_family"])

products.to_csv(OUTPUT / "product_master.csv", index=False)

# -----------------------------------------------------
# 2. COMPONENT MASTER
# -----------------------------------------------------

component_data = [
    ["COMP-001", "Gearbox Housing", 1200],
    ["COMP-002", "Input Shaft", 850],
    ["COMP-003", "Bearing", 250],
    ["COMP-004", "Gear", 600],
    ["COMP-005", "Fasteners", 15],
    ["COMP-006", "Pump Housing", 1100],
    ["COMP-007", "Hydraulic Cylinder", 1800],
    ["COMP-008", "Pump Impeller", 950],
    ["COMP-009", "Pump Motor", 2200],
    ["COMP-010", "Conveyor Frame", 1400],
    ["COMP-011", "Roller", 450],
    ["COMP-012", "Conveyor Belt", 300],
    ["COMP-013", "Drive Motor", 2100],
    ["COMP-014", "Coupling", 400],
    ["COMP-015", "Mounting Bracket", 180],
]

components = pd.DataFrame(
    component_data,
    columns=["component_id", "component_name", "unit_cost"]
)

components.to_csv(OUTPUT / "component_master.csv", index=False)

# -----------------------------------------------------
# 3. PLM BOM REVISION A
# -----------------------------------------------------

bom_definitions = {
    "PROD-001": [
        ("COMP-001", 1),
        ("COMP-002", 1),
        ("COMP-003", 2),
        ("COMP-004", 2),
        ("COMP-005", 8),
    ],
    "PROD-002": [
        ("COMP-006", 1),
        ("COMP-007", 2),
        ("COMP-008", 1),
        ("COMP-009", 1),
        ("COMP-015", 4),
    ],
    "PROD-003": [
        ("COMP-010", 1),
        ("COMP-011", 4),
        ("COMP-012", 1),
        ("COMP-013", 1),
        ("COMP-014", 2),
    ],
}

bom_a_rows = []

for product_id, items in bom_definitions.items():
    for component_id, quantity in items:
        bom_a_rows.append({
            "product_id": product_id,
            "component_id": component_id,
            "bom_revision": "A",
            "quantity_per_product": quantity,
            "revision_status": "Released"
        })

bom_a = pd.DataFrame(bom_a_rows)

# -----------------------------------------------------
# 4. ENGINEERING CHANGE ORDERS
# -----------------------------------------------------

change_definitions = [
    ["ECO-001", "PROD-001", "COMP-003", 2, 3,
     "Bearing design improvement"],
    ["ECO-002", "PROD-001", "COMP-005", 8, 10,
     "Fastener specification change"],
    ["ECO-003", "PROD-002", "COMP-007", 2, 3,
     "Hydraulic capacity improvement"],
    ["ECO-004", "PROD-003", "COMP-011", 4, 5,
     "Roller performance improvement"],
]

eco = pd.DataFrame(
    change_definitions,
    columns=[
        "eco_id", "product_id", "component_id",
        "old_quantity", "new_quantity", "change_reason"
    ]
)

eco["old_revision"] = "A"
eco["new_revision"] = "B"
eco["eco_status"] = "Released"

eco.to_csv(OUTPUT / "engineering_changes.csv", index=False)

# -----------------------------------------------------
# 5. PLM BOM REVISION B
# Apply released engineering changes
# -----------------------------------------------------

bom_b = bom_a.copy()
bom_b["bom_revision"] = "B"

for change in eco.itertuples():
    mask = (
        (bom_b["product_id"] == change.product_id) &
        (bom_b["component_id"] == change.component_id)
    )
    bom_b.loc[mask, "quantity_per_product"] = change.new_quantity

bom_b["revision_status"] = "Released"

bom_a.to_csv(OUTPUT / "plm_bom_revision_A.csv", index=False)
bom_b.to_csv(OUTPUT / "plm_bom_revision_B.csv", index=False)

bom_history = pd.concat([bom_a, bom_b], ignore_index=True)
bom_history.to_csv(OUTPUT / "plm_bom_revision_history.csv", index=False)

# -----------------------------------------------------
# 6. ERP INVENTORY
# -----------------------------------------------------

stock_values = [
    20, 15, 18, 25, 100,
    12, 10, 15, 8, 20,
    30, 12, 10, 25, 18
]

inventory = components[["component_id", "component_name"]].copy()
inventory["available_stock"] = stock_values
inventory["reserved_stock"] = [
    2, 3, 2, 4, 10, 2, 3, 2, 2, 3, 5, 2, 2, 4, 2
]
inventory["reorder_level"] = 20
inventory["warehouse"] = "MAIN-WH"

inventory.to_csv(OUTPUT / "erp_inventory.csv", index=False)

# -----------------------------------------------------
# 7. SUPPLIER MASTER
# -----------------------------------------------------

suppliers = pd.DataFrame([
    ["SUP-001", "Alpha Components", 7],
    ["SUP-002", "Precision Industries", 14],
    ["SUP-003", "Global Manufacturing", 21],
], columns=["supplier_id", "supplier_name", "lead_time_days"])

suppliers.to_csv(OUTPUT / "supplier_master.csv", index=False)

# -----------------------------------------------------
# 8. PURCHASE ORDERS
# -----------------------------------------------------

po_quantities = [
    10, 10, 5, 10, 20,
    10, 5, 10, 5, 10,
    10, 5, 5, 10, 5
]

po_rows = []

for i, component in enumerate(components["component_id"]):
    ordered = po_quantities[i]
    received = min(2, ordered)

    po_rows.append({
        "po_id": f"PO-{i+1:03d}",
        "component_id": component,
        "supplier_id": suppliers.iloc[i % 3]["supplier_id"],
        "ordered_quantity": ordered,
        "received_quantity": received,
        "open_po_quantity": ordered - received,
        "po_status": "Open" if ordered > received else "Closed"
    })

purchase_orders = pd.DataFrame(po_rows)
purchase_orders.to_csv(OUTPUT / "purchase_orders.csv", index=False)

# -----------------------------------------------------
# 9. PRODUCTION ORDERS
# -----------------------------------------------------

production = pd.DataFrame([
    ["PRD-001", "PROD-001", 30, "Planned"],
    ["PRD-002", "PROD-002", 20, "Released"],
    ["PRD-003", "PROD-003", 25, "Planned"],
], columns=[
    "production_order_id", "product_id",
    "planned_quantity", "production_status"
])

production.to_csv(OUTPUT / "production_orders.csv", index=False)

# -----------------------------------------------------
# 10. MRP CALCULATION
# Calculate requirements for both BOM revisions
# -----------------------------------------------------

def calculate_mrp(bom, revision):

    demand = bom.merge(
        production[["production_order_id", "product_id",
                    "planned_quantity"]],
        on="product_id",
        how="left"
    )

    demand["required_quantity"] = (
        demand["quantity_per_product"] *
        demand["planned_quantity"]
    )

    # Aggregate demand by component
    demand = demand.groupby("component_id", as_index=False).agg(
        total_required_quantity=("required_quantity", "sum")
    )

    result = demand.merge(inventory, on="component_id")
    result = result.merge(
        purchase_orders[
            ["component_id", "open_po_quantity"]
        ],
        on="component_id"
    )

    result["net_available_stock"] = (
        result["available_stock"] - result["reserved_stock"]
    ).clip(lower=0)

    result["total_supply"] = (
        result["net_available_stock"] +
        result["open_po_quantity"]
    )

    result["net_shortage"] = (
        result["total_required_quantity"] -
        result["total_supply"]
    ).clip(lower=0)

    result["material_coverage_percent"] = (
        result["total_supply"] /
        result["total_required_quantity"].replace(0, 1) * 100
    ).round(2)

    result["mrp_status"] = result["net_shortage"].apply(
        lambda x: "SHORTAGE" if x > 0 else "COVERED"
    )

    result["bom_revision"] = revision

    return result

mrp_a = calculate_mrp(bom_a, "A")
mrp_b = calculate_mrp(bom_b, "B")

mrp = pd.concat([mrp_a, mrp_b], ignore_index=True)

mrp.to_csv(OUTPUT / "mrp_results.csv", index=False)

# -----------------------------------------------------
# 11. ENGINEERING CHANGE IMPACT ANALYSIS
# -----------------------------------------------------

impact = eco.merge(
    production[["product_id", "planned_quantity"]],
    on="product_id",
    how="left"
)

impact["quantity_change_per_product"] = (
    impact["new_quantity"] - impact["old_quantity"]
)

impact["additional_material_requirement"] = (
    impact["quantity_change_per_product"] *
    impact["planned_quantity"]
)

impact["additional_material_cost"] = (
    impact["additional_material_requirement"] *
    impact["component_id"].map(
        components.set_index("component_id")["unit_cost"]
    )
)

impact = impact.merge(
    mrp_b[[
        "component_id", "total_required_quantity",
        "net_shortage", "mrp_status",
        "material_coverage_percent"
    ]],
    on="component_id",
    how="left"
)

impact["impact_priority"] = impact["net_shortage"].apply(
    lambda x: "HIGH" if x > 0 else "REVIEW"
)

impact.to_csv(
    OUTPUT / "engineering_change_impact.csv",
    index=False
)

# -----------------------------------------------------
# 12. SUPPLIER PERFORMANCE
# -----------------------------------------------------

performance = suppliers.copy()

performance["on_time_delivery_percent"] = [94, 82, 88]
performance["quality_acceptance_percent"] = [98, 95, 91]

performance["performance_status"] = performance[
    "on_time_delivery_percent"
].apply(lambda x: "GOOD" if x >= 90 else "REVIEW")

performance.to_csv(
    OUTPUT / "supplier_performance.csv",
    index=False
)

# -----------------------------------------------------
# 13. PROCUREMENT RECOMMENDATIONS
# -----------------------------------------------------

recommendations = mrp_b[
    ["component_id", "total_required_quantity",
     "net_shortage", "mrp_status"]
].copy()

recommendations["recommendation"] = recommendations[
    "net_shortage"
].apply(
    lambda x: "Raise or expedite purchase order"
    if x > 0 else "No immediate purchase required"
)

recommendations["priority"] = recommendations[
    "net_shortage"
].apply(
    lambda x: "HIGH" if x > 0 else "NORMAL"
)

recommendations.to_csv(
    OUTPUT / "procurement_recommendations.csv",
    index=False
)

# -----------------------------------------------------
# 14. DATASET VALIDATION SUMMARY
# -----------------------------------------------------

summary_rows = []

for file in sorted(OUTPUT.glob("*.csv")):
    data = pd.read_csv(file)

    summary_rows.append({
        "dataset": file.name,
        "row_count": len(data),
        "column_count": len(data.columns),
        "duplicate_rows": int(data.duplicated().sum()),
        "missing_cells": int(data.isna().sum().sum())
    })

summary = pd.DataFrame(summary_rows)
summary.to_csv(OUTPUT / "dataset_summary.csv", index=False)

# -----------------------------------------------------
# 15. EXECUTION REPORT
# -----------------------------------------------------

print("\nPLM-ERP DATA GENERATION COMPLETED")
print("--------------------------------")
print(summary.to_string(index=False))

print("\nEngineering Change Impact:")
print(
    impact[[
        "eco_id", "component_id",
        "additional_material_requirement",
        "additional_material_cost",
        "net_shortage", "impact_priority"
    ]].to_string(index=False)
)

print("\nMRP Revision A vs Revision B:")
print(
    mrp.groupby(["bom_revision", "mrp_status"])
       .size()
       .unstack(fill_value=0)
       .to_string()
)

print(f"\nGenerated CSV files in: {OUTPUT.resolve()}")
