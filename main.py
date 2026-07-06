from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from enum import Enum
from typing import List, Optional
from datetime import date

app = FastAPI(title="Logistics Partner API")

class CarrierStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"

class ShiftType(str, Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    NIGHT = "NIGHT"

class CarrierBase(BaseModel):
    code: str
    name: str = Field(..., min_length=3)
    max_weight_capacity: int = Field(..., gt=0)
    status: CarrierStatus

class CarrierCreate(CarrierBase):
    pass

class CarrierUpdate(CarrierBase):
    pass

class Carrier(CarrierBase):
    id: int

class ShipmentBase(BaseModel):
    carrier_id: int
    order_reference: str
    total_weight: int = Field(..., gt=0)
    dispatch_date: date
    shift: ShiftType

class ShipmentCreate(ShipmentBase):
    pass

class Shipment(ShipmentBase):
    id: int


carriers_db = [
    {"id": 1, "code": "GHN", "name": "Giao Hang Nhanh", "max_weight_capacity": 5000, "status": "ACTIVE"},
    {"id": 2, "code": "GHTK", "name": "Giao Hang Tiet Kiem", "max_weight_capacity": 3000, "status": "ACTIVE"},
    {"id": 3, "code": "VTP", "name": "Viettel Post", "max_weight_capacity": 10000, "status": "SUSPENDED"}
]

shipments_db = [
    {
        "id": 1,
        "carrier_id": 1,
        "order_reference": "ORD-2026-001",
        "total_weight": 4200,
        "dispatch_date": "2026-07-01",
        "shift": "MORNING"
    }
]

carrier_id_counter = 4
shipment_id_counter = 2


@app.post("/carriers", response_model=Carrier, status_code=201)
def create_carrier(carrier: CarrierCreate):
    global carrier_id_counter
    
    if any(c["code"].upper() == carrier.code.upper() for c in carriers_db):
        raise HTTPException(status_code=400, detail="Carrier code must be unique")
    
    new_carrier = carrier.dict()
    new_carrier["id"] = carrier_id_counter
    carriers_db.append(new_carrier)
    
    carrier_id_counter += 1
    return new_carrier

@app.get("/carriers", response_model=List[Carrier])
def get_carriers(
    keyword: Optional[str] = Query(None, description="Search by code or name (case-insensitive)"),
    status: Optional[CarrierStatus] = Query(None, description="Filter by exact status"),
    min_weight: Optional[int] = Query(None, description="Minimum max_weight_capacity")
):
    results = carriers_db
    
    if keyword:
        kw_lower = keyword.lower()
        results = [c for c in results if kw_lower in c["code"].lower() or kw_lower in c["name"].lower()]
    
    if status:
        results = [c for c in results if c["status"] == status.value]
        
    if min_weight is not None:
        results = [c for c in results if c["max_weight_capacity"] >= min_weight]
        
    return results

@app.get("/carriers/{carrier_id}", response_model=Carrier)
def get_carrier(carrier_id: int):
    carrier = next((c for c in carriers_db if c["id"] == carrier_id), None)
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    return carrier

@app.put("/carriers/{carrier_id}", response_model=Carrier)
def update_carrier(carrier_id: int, carrier_update: CarrierUpdate):
    carrier_idx = next((i for i, c in enumerate(carriers_db) if c["id"] == carrier_id), None)
    if carrier_idx is None:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    if any(c["code"].upper() == carrier_update.code.upper() and c["id"] != carrier_id for c in carriers_db):
        raise HTTPException(status_code=400, detail="Carrier code must be unique")
    
    updated_data = carrier_update.dict()
    updated_data["id"] = carrier_id
    carriers_db[carrier_idx] = updated_data
    
    return updated_data

@app.delete("/carriers/{carrier_id}", status_code=204)
def delete_carrier(carrier_id: int):
    carrier_idx = next((i for i, c in enumerate(carriers_db) if c["id"] == carrier_id), None)
    if carrier_idx is None:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    carriers_db.pop(carrier_idx)
    return None


@app.post("/shipments", response_model=Shipment, status_code=201)
def create_shipment(shipment: ShipmentCreate):
    global shipment_id_counter
    
    carrier = next((c for c in carriers_db if c["id"] == shipment.carrier_id), None)
    if not carrier:
        raise HTTPException(status_code=400, detail="Carrier does not exist")
    
    if carrier["status"] != CarrierStatus.ACTIVE.value:
        raise HTTPException(status_code=400, detail="Carrier is not active")
        
    if shipment.total_weight > carrier["max_weight_capacity"]:
        raise HTTPException(
            status_code=400, 
            detail=f"Total weight exceeds carrier's maximum capacity ({carrier['max_weight_capacity']})"
        )
        
    dispatch_date_str = shipment.dispatch_date.isoformat()
    is_duplicate = any(
        s["carrier_id"] == shipment.carrier_id and
        s["dispatch_date"] == dispatch_date_str and
        s["shift"] == shipment.shift.value
        for s in shipments_db
    )
    if is_duplicate:
        raise HTTPException(
            status_code=400, 
            detail="Carrier is already scheduled for a shipment on this date and shift"
        )
    
    new_shipment = shipment.dict()
    new_shipment["id"] = shipment_id_counter
    new_shipment["dispatch_date"] = dispatch_date_str
    new_shipment["shift"] = new_shipment["shift"].value
    
    shipments_db.append(new_shipment)
    shipment_id_counter += 1
    
    return new_shipment

@app.get("/shipments", response_model=List[Shipment])
def get_shipments():
    return shipments_db