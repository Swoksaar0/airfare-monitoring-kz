from contextlib import asynccontextmanager
from datetime import date
import secrets
from typing import List, Optional
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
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
from app.services.observations import group_observations, is_current_observation
from app.services.collector import (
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


@app.exception_handler(RequestValidationError)
async def validation_error_response(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": error["loc"], "type": error["type"], "msg": "Invalid request value"}
        for error in exc.errors()
    ]})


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
        provided.encode("utf-8"), settings.COLLECT_API_KEY.encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="Operator authorization required")

    try:
        if mode == "single":
            return collect_prices_for_active_routes(db, days_ahead=days_ahead)
        return run_automated_collection(db, mode=mode, trigger_mode="api")
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Collection failed") from None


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
    departure_date: date = Query(..., description="Фильтр по дате вылета"),
    only_fresh: bool = Query(True, description="Фильтровать устаревший кеш"),
    db: Session = Depends(get_db),
):
    route = db.query(Route).filter_by(id=route_id).first()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")

    query = db.query(PriceSnapshot).filter_by(
        route_id=route_id, departure_date=departure_date, is_demo=False
    )
    now = utcnow_naive()
    groups = group_observations(query.order_by(PriceSnapshot.collected_at.asc(), PriceSnapshot.id.asc()).all())
    return [
        PriceSnapshotOut.model_validate(group.snapshot).model_copy(update={
            "is_fresh": is_current_observation(group.snapshot, now),
            "seen_count": group.seen_count,
            "last_seen_at": group.last_seen_at,
        })
        for group in groups
        if not only_fresh or is_current_observation(group.snapshot, now)
    ]


@app.get(
    "/api/v1/routes/{route_id}/analytics",
    response_model=RouteAnalyticsOut,
    tags=["Prices & Analytics"],
)
def get_route_analytics(
    route_id: int,
    departure_date: date = Query(...),
    db: Session = Depends(get_db),
):
    route = db.query(Route).filter_by(id=route_id).first()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    return evaluate_route_price(db, route_id=route_id, dep_date=departure_date)


@app.post("/api/v1/alerts", response_model=AlertOut, tags=["Alerts"])
def create_price_alert(payload: AlertCreate, db: Session = Depends(get_db)):
    try:
        route = db.query(Route).filter_by(id=payload.route_id, is_active=True).first()
        if not route:
            raise HTTPException(status_code=404, detail="Route not found")

        alert = PriceAlert(**payload.model_dump())
        db.add(alert)
        db.flush()
        db.refresh(alert)
        response = AlertOut.model_validate(alert)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to persist price alert") from None
    return response
