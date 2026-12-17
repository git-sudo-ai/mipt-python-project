import os
import sys

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import BASE_DIR
from app.database import get_db, init_db
from app.models import AuditEvent, Terminal, UpdateTask
from app.services.monitoring_service import (
    get_city_summary,
    get_connection_summary,
    get_network_overview,
    get_priority_terminals,
    get_update_status_summary,
    get_vendor_summary,
)
from app.services.update_service import update_single_terminal

SITE_DIR = os.path.join(BASE_DIR, "site")
if SITE_DIR not in sys.path:
    sys.path.insert(0, SITE_DIR)

from routes import STATIC_DIR, router as site_router

init_db()

app = FastAPI(
    title="Веб-сервис мониторинга и обновления платежных терминалов",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(site_router)


@app.get("/api/dashboard")
def api_dashboard(db: Session = Depends(get_db)):  # данные для дашборда
    return {
        "overview": get_network_overview(db),
        "update_statuses": get_update_status_summary(db),
        "cities": get_city_summary(db),
        "connections": get_connection_summary(db),
        "vendors": get_vendor_summary(db),
        "priority_terminals": get_priority_terminals(db, limit=10),
    }


@app.get("/api/terminals")
def api_list_terminals(
    q: str = "",
    city: str = "ALL",
    vendor: str = "ALL",
    status: str = "ALL",
    update_status: str = "ALL",
    limit: int = Query(default=150, ge=1, le=500),
    db: Session = Depends(get_db),
):  # список терминалов с фильтрами
    query = db.query(Terminal)
    if city != "ALL":
        query = query.filter(Terminal.city == city)
    if vendor != "ALL":
        query = query.filter(Terminal.vendor == vendor)
    if status != "ALL":
        query = query.filter(Terminal.status == status)
    if update_status != "ALL":
        query = query.filter(Terminal.update_status == update_status)
    clean_query = q.strip()
    if clean_query:
        search_text = f"%{clean_query}%"
        query = query.filter(
            (Terminal.terminal_id.ilike(search_text))
            | (Terminal.merchant_name.ilike(search_text))
            | (Terminal.address.ilike(search_text))
        )
    terminals = query.order_by(Terminal.terminal_id.asc()).limit(limit).all()
    return {
        "count": len(terminals),
        "items": [t.to_dict() for t in terminals],
    }


@app.get("/api/terminals/{terminal_id}")
def api_terminal_detail(
    terminal_id: str, db: Session = Depends(get_db)
):  # данные одного терминала
    terminal = db.query(Terminal).filter(Terminal.terminal_id == terminal_id).first()
    if not terminal:
        raise HTTPException(status_code=404, detail="Терминал не найден")
    return {
        "terminal": terminal.to_dict(),
        "is_hot": terminal.is_hot(),
        "needs_update": terminal.needs_update(),
    }


@app.post("/api/terminals/{terminal_id}/ping")
def api_ping_terminal(
    terminal_id: str, db: Session = Depends(get_db)
):  # пинг терминала
    terminal = db.query(Terminal).filter(Terminal.terminal_id == terminal_id).first()
    if not terminal:
        raise HTTPException(status_code=404, detail="Терминал не найден")
    try:
        terminal.status = "ONLINE"
        terminal.reader_errors_count = 0
        db.add(
            AuditEvent(
                event_type="PING",
                description=f"Пинг {terminal.terminal_id} успешен",
                severity="INFO",
            )
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Ошибка сохранения в базу")
    return {
        "success": True,
        "terminal_id": terminal.terminal_id,
        "status": terminal.status,
    }


@app.get("/api/updates")
def api_updates_info(db: Session = Depends(get_db)):  # история обновлений
    tasks = db.query(UpdateTask).order_by(UpdateTask.started_at.desc()).limit(20).all()
    history = [
        {
            "id": t.id,
            "terminal_id": t.terminal.terminal_id,
            "from_version": t.from_version,
            "target_version": t.target_version,
            "status": t.status,
            "started_at": t.started_at.strftime("%Y-%m-%d %H:%M:%S"),
        }
        for t in tasks
    ]
    return {"history": history}


@app.post("/api/updates/deploy/{terminal_id}")
def api_deploy_single(
    terminal_id: str,
    target_version: str | None = None,
    db: Session = Depends(get_db),
):  # обновление терминала
    ok, message = update_single_terminal(db, terminal_id, target_version=target_version)
    if not ok and message == "Терминал не найден":
        raise HTTPException(status_code=404, detail=message)
    return {"success": ok, "message": message}


@app.get("/api/events")
def api_events(
    limit: int = Query(default=20, ge=1, le=200), db: Session = Depends(get_db)
):  # журнал событий
    events = (
        db.query(AuditEvent).order_by(AuditEvent.timestamp.desc()).limit(limit).all()
    )
    return [
        {
            "id": e.id,
            "timestamp": e.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "event_type": e.event_type,
            "description": e.description,
            "severity": e.severity,
        }
        for e in events
    ]