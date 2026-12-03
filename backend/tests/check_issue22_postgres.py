from datetime import date, timedelta
from decimal import Decimal
import os
import re
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import event, text, update
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import CollectionRun, PriceAlert, PriceSnapshot, Route, utcnow_naive
from app.services.collector import seed_initial_routes


def prepare_database():
    expected = os.environ.get("ISSUE22_TEST_DATABASE", "")
    if not re.fullmatch(r"airfare_issue22_test_[0-9]+", expected):
        raise RuntimeError("A dedicated Issue 22 test database is required")
    if engine.dialect.name != "postgresql" or engine.url.host != "127.0.0.1":
        raise RuntimeError("Only local PostgreSQL is allowed")
    if settings.DATABASE_URL_UNPOOLED:
        raise RuntimeError("Direct migration URL must be empty for this test")
    with engine.connect() as conn:
        if conn.execute(text("SELECT current_database()")).scalar_one() != expected:
            raise RuntimeError("Unexpected database")
        if conn.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'")).scalar_one():
            raise RuntimeError("Test database must be empty")
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_initial_routes(db)
    print("PASS: dedicated empty PostgreSQL database", flush=True)


def check_rollbacks():
    target = date.today() + timedelta(days=7)
    now = utcnow_naive()
    with SessionLocal() as db:
        rid = db.query(Route).order_by(Route.id).first().id
        db.query(Route).filter(Route.id != rid).update({Route.is_active: False})
        db.add(PriceSnapshot(route_id=rid, departure_date=target, price_kzt=Decimal("25000.01"),
                             source_found_at=now, collected_at=now, is_fresh=True, days_before_departure=7))
        db.add(PriceAlert(route_id=rid, departure_date=target, device_token="offline-fixture-old",
                          threshold_kzt=Decimal("30000.00")))
        db.commit()

    injected = []

    def fail_commit(session):
        session.flush()
        injected.append((session.query(PriceSnapshot).count(), session.query(PriceAlert).count()))
        session.execute(update(PriceAlert).values(threshold_kzt=0))

    quote = {"price": "10000.25", "provider": "travelpayouts", "found_at": now.isoformat() + "Z"}
    with patch.object(settings, "COLLECT_API_KEY", "offline-operator"), patch.object(
        settings, "TRAVELPAYOUTS_TOKEN", "offline-tp"
    ), patch.object(settings, "SERPAPI_KEY", ""), patch.object(settings, "MAX_REQUESTS_PER_RUN", 1), patch(
        "app.services.collector.fetch_route_price_from_api", return_value=quote
    ), patch("app.services.collector.fetch_travelpayouts_month_quotes", return_value={
        "status": "ok", "quotes": [dict(quote, departure_date=target)]
    }), patch("app.services.collector.httpx.Client") as http, TestClient(app) as client:
        event.listen(Session, "before_commit", fail_commit)
        try:
            response = client.post("/api/v1/alerts", json={"device_token": "offline-fixture-new",
                "route_id": rid, "departure_date": target.isoformat(), "threshold_kzt": 35000})
            assert response.status_code == 500
            assert response.json() == {"detail": "Failed to persist price alert"}
            assert injected[-1] == (1, 2)
            print("PASS: alert insertion rolled back after a constraint failure", flush=True)
            for mode in ("single", "travelpayouts"):
                response = client.post("/api/v1/collect", params={"mode": mode},
                                       headers={"X-Collect-Token": "offline-operator"})
                assert response.status_code == 500
                assert response.json() == {"detail": "Collection failed"}
                assert injected[-1] == (2, 1)
                with SessionLocal() as db:
                    assert db.query(CollectionRun).count() == 0
                    row = db.query(PriceSnapshot).one()
                    assert row.price_kzt == Decimal("25000.01")
                    alert = db.query(PriceAlert).one()
                    assert alert.threshold_kzt == Decimal("30000.00")
                    assert alert.last_notified_at is None
                    assert alert.last_notified_price_kzt is None
                history = client.get(f"/api/v1/routes/{rid}/history", params={
                    "departure_date": target.isoformat(), "only_fresh": False})
                assert history.status_code == 200
                assert [r["price_kzt"] for r in history.json()] == [25000.01]
                print(f"PASS: {mode} collection, alert state and history rolled back", flush=True)
        finally:
            event.remove(Session, "before_commit", fail_commit)
        assert len(injected) == 3
        http.return_value.__enter__.return_value.get.assert_not_called()


if __name__ == "__main__":
    prepare_database()
    check_rollbacks()
    print("ALL ISSUE 22 POSTGRESQL CHECKS PASSED", flush=True)
