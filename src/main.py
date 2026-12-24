import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from secrets import choice
from string import ascii_uppercase, digits
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.staticfiles import StaticFiles

from .database import get_db, init_db
from .model import Shipment, ShipmentHistory
from .schemas import ShipmentCreate, ShipmentResponse, ShipmentStatusUpdate


class JsonFormatter(logging.Formatter):
    """Format application logs as one structured JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in ("request_id", "method", "path", "status_code", "duration_ms"):
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        return json.dumps(payload, ensure_ascii=False)


logger = logging.getLogger("cargo_tracking.api")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
logger.setLevel(logging.INFO)
logger.propagate = False

app = FastAPI(
    title="Cargo Tracking System API",
    version="1.0.0",
    description="Kargo gönderisi oluşturma ve takip API'si.",
)

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

VALID_TRANSITIONS = {
    "ACCEPTED": {"IN_TRANSIT", "CANCELLED"},
    "IN_TRANSIT": {"OUT_FOR_DELIVERY", "CANCELLED"},
    "OUT_FOR_DELIVERY": {"DELIVERED"},
    "DELIVERED": set(),
    "CANCELLED": set(),
}

CANCELLABLE_STATUSES = {"ACCEPTED", "IN_TRANSIT"}


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid4()))
    started_at = time.perf_counter()
    response = None
    try:
        response = await call_next(request)
        return response
    finally:
        duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
        status_code = response.status_code if response is not None else 500
        logger.info(
            "request completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "duration_ms": duration_ms,
            },
        )
        if response is not None:
            response.headers["X-Request-ID"] = request_id


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/", include_in_schema=False)
def root() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health", status_code=status.HTTP_200_OK, summary="Servis sağlık kontrolü")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "cargo-tracking-system",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def generate_tracking_code() -> str:
    suffix = "".join(choice(ascii_uppercase + digits) for _ in range(5))
    return f"TR-{datetime.utcnow():%Y%m}-{suffix}"


def create_unique_tracking_code(db: Session) -> str:
    for _ in range(10):
        code = generate_tracking_code()
        if db.query(Shipment.id).filter(Shipment.tracking_code == code).first() is None:
            return code
    raise RuntimeError("Unable to generate a unique tracking code")


def get_shipment_or_404(tracking_code: str, db: Session) -> Shipment:
    shipment = db.query(Shipment).filter(Shipment.tracking_code == tracking_code).first()
    if shipment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")
    return shipment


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
    shipment.history.append(ShipmentHistory(status="ACCEPTED", location="Origin"))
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


@app.get(
    "/shipments",
    response_model=list[ShipmentResponse],
    status_code=status.HTTP_200_OK,
    summary="Gönderileri listele",
)
def list_shipments(
    shipment_status: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> list[Shipment]:
    query = db.query(Shipment).order_by(Shipment.created_at.desc())
    if shipment_status is not None:
        normalized_status = shipment_status.strip().upper()
        if normalized_status not in VALID_TRANSITIONS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unknown shipment status: {normalized_status}",
            )
        query = query.filter(Shipment.status == normalized_status)
    return query.all()


@app.get(
    "/shipments/{tracking_code}",
    response_model=ShipmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Takip koduyla gönderi sorgula",
)
def get_shipment(tracking_code: str, db: Session = Depends(get_db)) -> Shipment:
    return get_shipment_or_404(tracking_code, db)


@app.patch(
    "/shipments/{tracking_code}/status",
    response_model=ShipmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Gönderi durumunu güncelle",
)
def update_shipment_status(
    tracking_code: str,
    payload: ShipmentStatusUpdate,
    db: Session = Depends(get_db),
) -> Shipment:
    shipment = get_shipment_or_404(tracking_code, db)
    next_status = payload.status.strip().upper()
    allowed_statuses = VALID_TRANSITIONS.get(shipment.status, set())
    if next_status not in VALID_TRANSITIONS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown shipment status: {next_status}",
        )
    if next_status not in allowed_statuses:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid status transition: {shipment.status} -> {next_status}",
        )

    shipment.status = next_status
    shipment.history.append(
        ShipmentHistory(status=next_status, location=payload.location.strip())
    )
    db.commit()
    db.refresh(shipment)
    return shipment


@app.delete(
    "/shipments/{tracking_code}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Gönderiyi iptal et",
)
def cancel_shipment(tracking_code: str, db: Session = Depends(get_db)) -> Response:
    shipment = get_shipment_or_404(tracking_code, db)
    if shipment.status not in CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Shipment cannot be cancelled after it is out for delivery",
        )
    db.delete(shipment)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
