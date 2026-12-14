"""Material Inventory & Supplier Delay endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Query

from backend.services.data_loader import get_datastore

router = APIRouter(prefix="/api/inventory", tags=["Inventory"])


@router.get("")
def get_inventory(shortage_only: bool = Query(False)):
    ds = get_datastore()
    df = ds.inventory.copy()
    if shortage_only:
        df = df[df["material_shortage_flag"] == 1]

    df = df.sort_values(["material_shortage_flag", "shortage_units", "delivery_delay_days"], ascending=False)
    total_items = int(len(ds.inventory))
    shortage_items = int((ds.inventory["material_shortage_flag"] == 1).sum())
    total_shortage_cost = round(float(ds.inventory["estimated_shortage_cost_usd"].sum()), 2)
    avg_supplier_reliability = round(float(ds.suppliers["delivery_reliability"].mean()) * 100.0, 1)

    return {
        "is_synthetic": True,
        "summary": {
            "total_skus_tracked": total_items,
            "shortage_warnings": shortage_items,
            "estimated_shortage_cost_usd": total_shortage_cost,
            "avg_supplier_reliability_pct": avg_supplier_reliability,
        },
        "items": df.head(80).to_dict(orient="records"),
        "suppliers": ds.suppliers.sort_values("delivery_reliability").to_dict(orient="records"),
    }
