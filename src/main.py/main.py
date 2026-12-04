from datetime import datetime
from secrets import choice
from string import ascii_uppercase, digits

from fastapi import Depends, FastAPI, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db, init_db
from .model import Shipment, ShipmentHistory
from .schemas import ShipmentCreate, ShipmentResponse

app = FastAPI(
    title="Cargo Tracking System API",
    version="1.0.0",
    description="Kargo gönderisi oluşturma ve takip API'si.",
)


@app.on_event("startup")
def startup() -> None:
    init_db()


def generate_tracking_code() -> str:
    suffix = "".join(choice(ascii_uppercase + digits) for _ in range(5))
    return f"TR-{datetime.utcnow():%Y%m}-{suffix}"


def create_unique_tracking_code(db: Session) -> str:
    for _ in range(10):
        code = generate_tracking_code()
        if db.query(Shipment.id).filter(Shipment.tracking_code == code).first() is None:
            return code
    raise RuntimeError("Unable to generate a unique tracking code")


@app.post(
    "/shipments",
    response_model=ShipmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Yeni gönderi oluştur",
)
def create_shipment(payload: ShipmentCreate, db: Session = Depends(get_db)) -> Shipment:
    shipment = Shipment(
        tracking_code=create_unique_tracking_code(db),
        sender_name=payload.sender_name,
        receiver_name=payload.receiver_name,
        receiver_address=payload.receiver_address,
        weight_kg=payload.weight_kg,
        status="ACCEPTED",
    )
    shipment.history.append(
        ShipmentHistory(status="ACCEPTED", location="Origin")
    )
    db.add(shipment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        shipment.tracking_code = create_unique_tracking_code(db)
        db.add(shipment)
        db.commit()
    db.refresh(shipment)
    return shipment
