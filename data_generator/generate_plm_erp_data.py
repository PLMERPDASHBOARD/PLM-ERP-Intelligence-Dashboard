
import pandas as pd
import numpy as np
from pathlib import Path

# Reproducible synthetic manufacturing dataset
rng = np.random.default_rng(42)

OUTPUT = Path("datasets")
OUTPUT.mkdir(parents=True, exist_ok=True)

# -----------------------------
# 1. PRODUCT MASTER
# -----------------------------
products = pd.DataFrame([
    {"product_id": "PROD-001", "product_name": "Industrial Gearbox",
     "product_family": "Power Transmission"},
    {"product_id": "PROD-002", "product_name": "Hydraulic Pump",
     "product_family": "Fluid Power"},
    {"product_id": "PROD-003", "product_name": "Conveyor Assembly",
     "product_family": "Material Handling"},
])

products.to_csv(OUTPUT / "product_master.csv", index=False)

# -----------------------------
# 2. COMPONENT MASTER
# -----------------------------
components = pd.DataFrame([
    {"component_id": "COMP-001", "component_name": "Housing", "unit_cost": 1200},
    {"component_id": "COMP-002", "component_name": "Input Shaft", "unit_cost": 850},
    {"component_id": "COMP-003", "component_name": "Bearing", "unit_cost": 250},
    {"component_id": "COMP-004", "component_name": "Gear", "unit_cost": 600},
    {"component_id": "COMP-005", "component_name": "Fasteners", "unit_cost": 15},
    {"component_id": "COMP-006", "component_name": "Hydraulic Cylinder", "unit_cost": 1800},
    {"component_id": "COMP-007", "component_name": "Pump Impeller", "unit_cost": 950},
    {"component_id": "COMP-008", "component_name": "Motor", "unit_cost": 2200},
    {"component_id": "COMP-009", "component_name": "Roller", "unit_cost": 450},
    {"component_id": "COMP-010", "component_name": "Belt", "unit_cost": 300},
])

components.to_csv(OUTPUT / "component_master.csv", index=False)

# -----------------------------
# 3. PLM BILL OF MATERIALS
# -----------------------------
bom_rows = []

bom_map = {
    "PROD-001": ["COMP-001", "COMP-002", "COMP-003", "COMP-004", "COMP-005"],
    "PROD-002": ["COMP-001", "COMP-006", "COMP-007", "COMP-008", "COMP-005"],
    "PROD-003": ["COMP-001", "COMP-008", "COMP-009", "COMP-010", "COMP-005"],
}

for product_id, component_list in bom_map.items():
    for component_id in component_list:
        qty = int(rng.integers(1, 5))
        bom_rows.append({
            "product_id": product_id,
            "component_id": component_id,
            "bom_revision": "A",
            "quantity_per_product": qty,
            "revision_status": "Released"
        })

bom = pd.DataFrame(bom_rows)
bom.to_csv(OUTPUT / "plm_bom.csv", index=False)

# -----------------------------
# 4. ENGINEERING CHANGE ORDERS
# -----------------------------
eco_rows = []

for i, row in bom.iterrows():
    if i % 3 == 0:
        eco_rows.append({
            "eco_id": f"ECO-{i+1:03d}",
            "product_id": row["product_id"],
            "component_id": row["component_id"],
            "old_revision": "A",
            "new_revision": "B",
            "old_quantity": int(row["quantity_per_product"]),
            "new_quantity": int(row["quantity_per_product"]) + 1,
            "change_reason": "Design improvement",
            "eco_status": "Released"
        })

eco = pd.DataFrame(eco_rows)
eco.to_csv(OUTPUT / "engineering_changes.csv", index=False)

# -----------------------------
# 5. ERP INVENTORY
# -----------------------------
inventory = components[["component_id", "component_name"]].copy()
inventory["available_stock"] = rng.integers(5, 100, len(inventory))
inventory["reserved_stock"] = rng.integers(0, 10, len(inventory))
inventory["reorder_level"] = 20
inventory["warehouse"] = "MAIN-WH"

inventory.to_csv(OUTPUT / "erp_inventory.csv", index=False)

# -----------------------------
# 6. SUPPLIER MASTER
# -----------------------------
suppliers = pd.DataFrame([
    {"supplier_id": "SUP-001", "supplier_name": "Alpha Components",
     "lead_time_days": 7},
    {"supplier_id": "SUP-002", "supplier_name": "Precision Industries",
     "lead_time_days": 14},
    {"supplier_id": "SUP-003", "supplier_name": "Global Manufacturing",
     "lead_time_days": 21},
])

suppliers.to_csv(OUTPUT / "supplier_master.csv", index=False)

# -----------------------------
# 7. PURCHASE ORDERS
# -----------------------------
po_rows = []

for i, component in enumerate(components["component_id"]):
    po_rows.append({
        "po_id": f"PO-{i+1:03d}",
        "component_id": component,
        "supplier_id": suppliers.iloc[i % 3]["supplier_id"],
        "ordered_quantity": int(rng.integers(10, 60)),
        "received_quantity": int(rng.integers(0, 10)),
        "po_status": "Open"
    })

purchase_orders = pd.DataFrame(po_rows)
purchase_orders.to_csv(OUTPUT / "purchase_orders.csv", index=False)

# -----------------------------
# 8. PRODUCTION ORDERS
# -----------------------------
production = pd.DataFrame([
    {"production_order_id": "PRD-001", "product_id": "PROD-001",
     "planned_quantity": 30, "production_status": "Planned"},
    {"production_order_id": "PRD-002", "product_id": "PROD-002",
     "planned_quantity": 20, "production_status": "Released"},
    {"production_order_id": "PRD-003", "product_id": "PROD-003",
     "planned_quantity": 25, "production_status": "Planned"},
])

production.to_csv(OUTPUT / "production_orders.csv", index=False)

# -----------------------------
# 9. MRP CALCULATION
# -----------------------------
mrp_rows = []

for order in production.itertuples():
    product_bom = bom[bom["product_id"] == order.product_id]

    for item in product_bom.itertuples():
        required = int(item.quantity_per_product * order.planned_quantity)

        stock_row = inventory[
            inventory["component_id"] == item.component_id
        ].iloc[0]

        po_row = purchase_orders[
            purchase_orders["component_id"] == item.component_id
        ].iloc[0]

        available = int(stock_row["available_stock"])
        reserved = int(stock_row["reserved_stock"])
        open_po = int(
            po_row["ordered_quantity"] - po_row["received_quantity"]
        )

        net_shortage = max(
            0, required - max(0, available - reserved) - open_po
        )

        mrp_rows.append({
            "production_order_id": order.production_order_id,
            "product_id": order.product_id,
            "component_id": item.component_id,
            "required_quantity": required,
            "available_stock": available,
            "reserved_stock": reserved,
            "open_po_quantity": open_po,
            "net_shortage": net_shortage,
            "mrp_status": "SHORTAGE" if net_shortage > 0 else "COVERED"
        })

mrp = pd.DataFrame(mrp_rows)
mrp.to_csv(OUTPUT / "mrp_results.csv", index=False)

# -----------------------------
# 10. SUPPLIER PERFORMANCE
# -----------------------------
performance = suppliers.copy()
performance["on_time_delivery_percent"] = rng.integers(75, 100, len(suppliers))
performance["quality_acceptance_percent"] = rng.integers(90, 100, len(suppliers))
performance["performance_status"] = np.where(
    performance["on_time_delivery_percent"] >= 90,
    "GOOD", "REVIEW"
)

performance.to_csv(OUTPUT / "supplier_performance.csv", index=False)

# -----------------------------
# 11. ENGINEERING CHANGE IMPACT
# -----------------------------
impact = eco.merge(
    mrp,
    on=["product_id", "component_id"],
    how="left"
)

impact.to_csv(OUTPUT / "engineering_change_impact.csv", index=False)

# -----------------------------
# 12. VALIDATION SUMMARY
# -----------------------------
summary = pd.DataFrame([
    {"dataset": file.name, "rows": len(pd.read_csv(file))}
    for file in OUTPUT.glob("*.csv")
])

summary.to_csv(OUTPUT / "dataset_summary.csv", index=False)

print("PLM–ERP synthetic datasets generated successfully.")
print(summary.to_string(index=False))
print(f"\nOutput folder: {OUTPUT.resolve()}")
