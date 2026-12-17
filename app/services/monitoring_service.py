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


def get_update_status_summary(db):  # сколько терминалов в каком статусе обновления
    rows = (
        db.query(Terminal.update_status, func.count(Terminal.id))
        .group_by(Terminal.update_status)
        .all()
    )
    result = []
    for status, count in rows:
        result.append({"update_status": status, "count": count})
    return result


def get_vendor_summary(db):  # статистика по производителям
    rows = (
        db.query(Terminal.vendor, func.count(Terminal.id))
        .group_by(Terminal.vendor)
        .all()
    )
    result = []
    for vendor, total in rows:
        outdated = (
            db.query(Terminal)
            .filter(Terminal.vendor == vendor, Terminal.update_status != "UP_TO_DATE")
            .count()
        )
        failed = (
            db.query(Terminal)
            .filter(Terminal.vendor == vendor, Terminal.update_status == "FAILED")
            .count()
        )
        problems = (
            db.query(Terminal)
            .filter(Terminal.vendor == vendor, Terminal.status != "ONLINE")
            .count()
        )
        result.append(
            {
                "vendor": vendor,
                "total": total,
                "need_update": outdated,
                "failed_updates": failed,
                "problem_count": problems,
            }
        )
    return result


def get_city_summary(db):  # статистика по городам
    rows = (
        db.query(
            Terminal.city,
            func.count(Terminal.id),
            func.sum(Terminal.daily_tx_amount_rub),
        )
        .group_by(Terminal.city)
        .all()
    )
    result = []
    for city, total, turnover in rows:
        problems = (
            db.query(Terminal)
            .filter(Terminal.city == city, Terminal.status != "ONLINE")
            .count()
        )
        failed = (
            db.query(Terminal)
            .filter(Terminal.city == city, Terminal.update_status == "FAILED")
            .count()
        )
        result.append(
            {
                "city": city,
                "total": total,
                "problem_count": problems,
                "failed_updates": failed,
                "turnover_rub": round(turnover or 0.0, 2),
            }
        )
    result.sort(key=lambda item: item["problem_count"], reverse=True)
    return result


def get_connection_summary(db):  # статистика по типу связи
    rows = (
        db.query(Terminal.connection_type, func.count(Terminal.id))
        .group_by(Terminal.connection_type)
        .all()
    )
    result = []
    for conn_type, total in rows:
        problems = (
            db.query(Terminal)
            .filter(Terminal.connection_type == conn_type, Terminal.status != "ONLINE")
            .count()
        )
        failed = (
            db.query(Terminal)
            .filter(
                Terminal.connection_type == conn_type,
                Terminal.update_status == "FAILED",
            )
            .count()
        )
        result.append(
            {
                "connection_type": conn_type,
                "total": total,
                "problem_count": problems,
                "failed_updates": failed,
            }
        )
    return result


def get_priority_terminals(db, limit=10):  # проблемные терминалы в порядке важности
    terminals = db.query(Terminal).all()
    flagged = []
    for t in terminals:
        reasons = []
        score = 0
        if t.status in ("OFFLINE", "ERROR"):
            reasons.append(f"Статус {t.status}")
            score += 3
        elif t.status == "WARNING":
            reasons.append("Статус WARNING")
            score += 1
        if t.update_status == "FAILED":
            reasons.append("Сбой обновления")
            score += 2
        if t.paper_roll_status == "EMPTY":
            reasons.append("Закончилась лента")
            score += 2
        if t.cpu_temp_c >= 55.0:
            reasons.append(f"Перегрев {t.cpu_temp_c} C")
            score += 2
        if t.reader_errors_count >= 5:
            reasons.append(f"Ошибки ридера: {t.reader_errors_count}")
            score += 2
        if reasons:
            flagged.append(
                {
                    "terminal_id": t.terminal_id,
                    "city": t.city,
                    "merchant_name": t.merchant_name,
                    "status": t.status,
                    "update_status": t.update_status,
                    "daily_tx_amount_rub": round(t.daily_tx_amount_rub, 2),
                    "reasons": reasons,
                    "priority_score": score,
                }
            )
    flagged.sort(
        key=lambda item: (item["priority_score"], item["daily_tx_amount_rub"]),
        reverse=True,
    )
    return flagged[:limit]
