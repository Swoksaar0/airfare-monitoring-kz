from contextlib import asynccontextmanager
from datetime import date, timedelta
import secrets
from typing import List, Optional
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, SessionLocal, get_db, get_migration_engine
from app.models import CollectionRun, PriceAlert, PriceSnapshot, Route, utcnow_naive
from app.schemas import (
    AlertCreate,
    AlertOut,
    CollectionRunOut,
    PriceSnapshotOut,
    RouteAnalyticsOut,
    RouteOut,
)
from app.services.analytics import evaluate_route_price
from app.services.collector import (
    _source_time_is_fresh,
    collect_prices_for_active_routes,
    run_automated_collection,
    seed_initial_routes,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=get_migration_engine())
    with SessionLocal() as db:
        seed_initial_routes(db)
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Сервер мониторинга и анализа динамики минимальных цен на авиабилеты внутри РК",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _extract_operator_token(
    x_collect_token: Optional[str],
    authorization: Optional[str],
) -> Optional[str]:
    if x_collect_token:
        return x_collect_token.strip()
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "version": settings.VERSION}


@app.get("/api/v1/routes", response_model=List[RouteOut], tags=["Routes"])
def list_routes(db: Session = Depends(get_db)):
    return db.query(Route).filter_by(is_active=True).all()


@app.post("/api/v1/collect", tags=["Collector"])
def trigger_price_collection(
    days_ahead: int = Query(7, ge=1, le=60),
    mode: str = Query("single", pattern="^(single|hybrid|travelpayouts|serpapi)$"),
    x_collect_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    provided = _extract_operator_token(x_collect_token, authorization)
    if not settings.COLLECT_API_KEY or not provided or not secrets.compare_digest(
        provided, settings.COLLECT_API_KEY
    ):
        raise HTTPException(status_code=401, detail="Operator authorization required")

    if mode == "single":
        result = collect_prices_for_active_routes(db, days_ahead=days_ahead)
    else:
        result = run_automated_collection(db, mode=mode, trigger_mode="api")
    return result


@app.get("/api/v1/collection-runs", response_model=List[CollectionRunOut], tags=["Collector"])
def list_collection_runs(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return (
        db.query(CollectionRun)
        .order_by(CollectionRun.started_at.desc(), CollectionRun.id.desc())
        .limit(limit)
        .all()
    )


@app.get(
    "/api/v1/routes/{route_id}/history",
    response_model=List[PriceSnapshotOut],
    tags=["Prices & Analytics"],
)
def get_route_price_history(
    route_id: int,
    departure_date: Optional[date] = Query(default=None, description="Фильтр по дате вылета"),
    only_fresh: bool = Query(True, description="Фильтровать устаревший кеш"),
    db: Session = Depends(get_db),
):
    route = db.query(Route).filter_by(id=route_id).first()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")

    query = db.query(PriceSnapshot).filter_by(route_id=route_id, is_demo=False)
    if departure_date is not None:
        query = query.filter(PriceSnapshot.departure_date == departure_date)
    now = utcnow_naive()
    if only_fresh:
        query = query.filter(
            PriceSnapshot.is_fresh.is_(True),
            PriceSnapshot.source_found_at >= now - timedelta(hours=settings.CACHE_FRESHNESS_HOURS),
            PriceSnapshot.source_found_at <= now,
        )
    return [
        PriceSnapshotOut.model_validate(snapshot).model_copy(update={
            "is_fresh": snapshot.is_fresh and _source_time_is_fresh(snapshot.source_found_at, now),
        })
        for snapshot in query.order_by(PriceSnapshot.collected_at.asc(), PriceSnapshot.id.asc()).all()
    ]


@app.get(
    "/api/v1/routes/{route_id}/analytics",
    response_model=RouteAnalyticsOut,
    tags=["Prices & Analytics"],
)
def get_route_analytics(
    route_id: int,
    departure_date: date = Query(default_factory=lambda: date.today() + timedelta(days=7)),
    db: Session = Depends(get_db),
):
    route = db.query(Route).filter_by(id=route_id).first()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    return evaluate_route_price(db, route_id=route_id, dep_date=departure_date)


@app.post("/api/v1/alerts", response_model=AlertOut, tags=["Alerts"])
def create_price_alert(payload: AlertCreate, db: Session = Depends(get_db)):
    route = db.query(Route).filter_by(id=payload.route_id, is_active=True).first()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")

    alert = PriceAlert(**payload.model_dump())
    try:
        db.add(alert)
        db.commit()
        db.refresh(alert)
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to persist price alert")
    return alert
