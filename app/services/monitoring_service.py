from sqlalchemy import func

from app.models import Terminal
from app.services.external_api import convert_turnover


def get_network_overview(db):  # общая статистика по терминалам
    total = db.query(Terminal).count()
    online = db.query(Terminal).filter(Terminal.status == "ONLINE").count()
    warning = db.query(Terminal).filter(Terminal.status == "WARNING").count()
    offline = db.query(Terminal).filter(Terminal.status == "OFFLINE").count()
    error = db.query(Terminal).filter(Terminal.status == "ERROR").count()
    up_to_date = (
        db.query(Terminal).filter(Terminal.update_status == "UP_TO_DATE").count()
    )
    need_update = total - up_to_date
    failed_updates = (
        db.query(Terminal).filter(Terminal.update_status == "FAILED").count()
    )
    paper_empty = (
        db.query(Terminal).filter(Terminal.paper_roll_status == "EMPTY").count()
    )
    paper_low = db.query(Terminal).filter(Terminal.paper_roll_status == "LOW").count()
    overheated = db.query(Terminal).filter(Terminal.cpu_temp_c >= 55.0).count()
    reader_errors = db.query(Terminal).filter(Terminal.reader_errors_count >= 5).count()

    total_rub = db.query(func.sum(Terminal.daily_tx_amount_rub)).scalar() or 0.0
    avg_online_rub = (
        db.query(func.avg(Terminal.daily_tx_amount_rub))
        .filter(Terminal.status == "ONLINE")
        .scalar()
        or 0.0
    )
    daily_loss_rub = round(avg_online_rub * (offline + error), 2)
    health_pct = round((online / total) * 100, 1) if total > 0 else 0.0
    return {
        "total": total,
        "online": online,
        "warning": warning,
        "offline": offline,
        "error": error,
        "up_to_date": up_to_date,
        "need_update": need_update,
        "failed_updates": failed_updates,
        "paper_empty": paper_empty,
        "paper_low": paper_low,
        "overheated": overheated,
        "reader_errors": reader_errors,
        "health_pct": health_pct,
        "total_rub": round(total_rub, 2),
        "daily_loss_rub": daily_loss_rub,
        "currency": convert_turnover(total_rub),
    }
