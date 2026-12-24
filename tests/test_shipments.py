from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from src.database import get_db
from src.main import app
from src.model import Base


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def payload(sender: str = "Ali Veli") -> dict[str, object]:
    return {
        "sender_name": sender,
        "receiver_name": "Ayşe Demir",
        "receiver_address": "Kadıköy, İstanbul",
        "weight_kg": 2.5,
    }


def test_root_serves_the_dashboard(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "NOVA" in response.text


def test_dashboard_assets_are_served(client: TestClient) -> None:
    response = client.get("/static/app.js")

    assert response.status_code == 200
    assert "fetchShipments" in response.text


def test_health_endpoint_returns_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "cargo-tracking-system"


def test_status_filter_returns_only_matching_shipments(client: TestClient) -> None:
    accepted = client.post("/shipments", json=payload("Accepted Sender")).json()
    transit = client.post("/shipments", json=payload("Transit Sender")).json()
    client.patch(
        f"/shipments/{transit['tracking_code']}/status",
        json={"status": "IN_TRANSIT", "location": "İstanbul"},
    )

    response = client.get("/shipments?status=IN_TRANSIT")

    assert response.status_code == 200
    assert [item["tracking_code"] for item in response.json()] == [transit["tracking_code"]]
    assert accepted["status"] == "ACCEPTED"


def test_cancellation_is_allowed_before_dispatch_but_blocked_after_dispatch(
    client: TestClient,
) -> None:
    accepted = client.post("/shipments", json=payload()).json()
    assert client.delete(f"/shipments/{accepted['tracking_code']}").status_code == 204

    dispatched = client.post("/shipments", json=payload("Dispatched Sender")).json()
    client.patch(
        f"/shipments/{dispatched['tracking_code']}/status",
        json={"status": "IN_TRANSIT", "location": "Transfer Hub"},
    )
    client.patch(
        f"/shipments/{dispatched['tracking_code']}/status",
        json={"status": "OUT_FOR_DELIVERY", "location": "Local Depot"},
    )

    response = client.delete(f"/shipments/{dispatched['tracking_code']}")

    assert response.status_code == 409
    assert client.get(f"/shipments/{dispatched['tracking_code']}").status_code == 200


def test_status_update_records_history_with_timestamp(client: TestClient) -> None:
    created = client.post("/shipments", json=payload()).json()

    response = client.patch(
        f"/shipments/{created['tracking_code']}/status",
        json={"status": "IN_TRANSIT", "location": "Ankara Hub"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "IN_TRANSIT"
    assert len(body["history"]) == 2
    assert body["history"][-1]["status"] == "IN_TRANSIT"
    assert body["history"][-1]["location"] == "Ankara Hub"
    assert body["history"][-1]["timestamp"]


def test_unknown_status_filter_is_rejected(client: TestClient) -> None:
    response = client.get("/shipments?status=UNKNOWN")
    assert response.status_code == 422
