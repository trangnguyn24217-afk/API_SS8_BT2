import re
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List
from enum import Enum

app = FastAPI()

EMAIL_REGEX = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"

class AssetStatus(str, Enum):
    READY = "READY"
    ALLOCATED = "ALLOCATED"
    REPAIRING = "REPAIRING"
    SCRAPPED = "SCRAPPED"

class AssetCreate(BaseModel):
    serial_number: str
    model: str = Field(min_length=2, max_length=255)
    stock_available: int = Field(ge=0)
    status: AssetStatus

class AssetUpdate(BaseModel):
    serial_number: str
    model: str = Field(min_length=2, max_length=255)
    stock_available: int = Field(ge=0)
    status: AssetStatus

class Asset(AssetCreate):
    id: int

class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: str
    allocated_quantity: int = Field(gt=0)
    start_date: str
    duration_months: int = Field(ge=1, le=12)

    @field_validator("employee_email")
    @classmethod
    def validate_email(cls, v):
        if not re.match(EMAIL_REGEX, v):
            raise ValueError("Invalid email format")
        return v

class Allocation(AllocationCreate):
    id: int

assets: List[dict] = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": "READY"},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": "READY"},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": "REPAIRING"}
]

allocations: List[dict] = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12
    }
]


def get_asset_or_404(asset_id: int):
    for a in assets:
        if a["id"] == asset_id:
            return a
    raise HTTPException(status_code=404, detail="Asset not found")


@app.post("/assets", response_model=Asset, status_code=201)
def create_asset(payload: AssetCreate):
    for a in assets:
        if a["serial_number"] == payload.serial_number:
            raise HTTPException(status_code=400, detail="Serial number already exists")
    new_id = max([a["id"] for a in assets], default=0) + 1
    new_asset = {"id": new_id, **payload.dict()}
    assets.append(new_asset)
    return new_asset


@app.get("/assets", response_model=List[Asset])
def list_assets(
    keyword: Optional[str] = None,
    status: Optional[AssetStatus] = None,
    min_stock: Optional[int] = None
):
    result = assets
    if keyword:
        kw = keyword.lower()
        result = [a for a in result if kw in a["serial_number"].lower() or kw in a["model"].lower()]
    if status:
        result = [a for a in result if a["status"] == status]
    if min_stock is not None:
        result = [a for a in result if a["stock_available"] >= min_stock]
    return result


@app.get("/assets/{asset_id}", response_model=Asset)
def get_asset(asset_id: int):
    return get_asset_or_404(asset_id)


@app.put("/assets/{asset_id}", response_model=Asset)
def update_asset(asset_id: int, payload: AssetUpdate):
    asset = get_asset_or_404(asset_id)
    for a in assets:
        if a["serial_number"] == payload.serial_number and a["id"] != asset_id:
            raise HTTPException(status_code=400, detail="Serial number already exists")
    asset.update(payload.dict())
    return asset


@app.delete("/assets/{asset_id}", status_code=204)
def delete_asset(asset_id: int):
    asset = get_asset_or_404(asset_id)
    assets.remove(asset)
    return None


@app.post("/allocations", response_model=Allocation, status_code=201)
def create_allocation(payload: AllocationCreate):
    asset = None
    for a in assets:
        if a["id"] == payload.asset_id:
            asset = a
            break
    if asset is None:
        raise HTTPException(status_code=400, detail="Asset not found")
    if asset["status"] != "READY":
        raise HTTPException(status_code=400, detail="Asset is not ready for allocation")
    if payload.allocated_quantity > asset["stock_available"]:
        raise HTTPException(status_code=400, detail="Allocated quantity exceeds available stock")
    new_id = max([al["id"] for al in allocations], default=0) + 1
    new_allocation = {"id": new_id, **payload.dict()}
    allocations.append(new_allocation)
    return new_allocation


@app.get("/allocations", response_model=List[Allocation])
def list_allocations():
    return allocations