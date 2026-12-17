import os
import sys
from urllib.parse import parse_qs

SITE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SITE_DIR)
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.database import get_db, init_db
from app.models import AuditEvent, Terminal
from app.services.monitoring_service import get_network_overview
from app.services.update_service import update_single_terminal
from charts import add_chart, delete_chart, draw_chart, load_charts

TEMPLATES_DIR = os.path.join(SITE_DIR, "templates")
STATIC_DIR = os.path.join(SITE_DIR, "static")

init_db()
router = APIRouter()


def read_html(name):
    path = os.path.join(TEMPLATES_DIR, name)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


@router.get("/", response_class=HTMLResponse)
@router.get("/login", response_class=HTMLResponse)
def login_page():
    page = read_html("login.html").replace("{error_block}", "")
    return HTMLResponse(content=page)


@router.post("/login")
async def login(request: Request):
    text = (await request.body()).decode("utf-8")
    data = parse_qs(text)
    user_login = data.get("login", [""])[0].strip()
    user_password = data.get("password", [""])[0].strip()
    if user_login == "admin" and user_password == "admin":
        return RedirectResponse(url="/dashboard", status_code=303)
    error_html = '<p class="error-text">Неправильный логин или пароль</p>'
    page = read_html("login.html").replace("{error_block}", error_html)
    return HTMLResponse(content=page)


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(db: Session = Depends(get_db)):
    overview = get_network_overview(db)
    charts = load_charts()
    cards = []
    for i, chart in enumerate(charts):
        title = chart.get("title", "График")
        cards.append(
            f'<div class="card">'
            f'  <div class="chart-head">'
            f'    <div class="chart-title">{title}</div>'
            f'    <form action="/delete-chart/{i}" method="post">'
            f'      <button type="submit" class="btn btn-light btn-small">Удалить</button>'
            f'    </form>'
            f'  </div>'
            f'  <img src="/chart-img/{i}" alt="{title}" class="chart-img">'
            f'</div>'
        )

    rates = overview["currency"]["rates"]
    if rates:
        usd_rate = f'{rates["USD"]} ₽'
        eur_rate = f'{rates["EUR"]} ₽'
    else:
        usd_rate = "—"
        eur_rate = "—"
    total_rub_text = f"{int(overview['total_rub']):,}".replace(",", ".") + " ₽"
    loss_rub_text = f"{int(overview['daily_loss_rub']):,}".replace(",", ".") + " ₽"
    page = read_html("dashboard.html")
    page = page.replace("{total}", str(overview["total"]))
    page = page.replace("{in_network}", str(overview["online"] + overview["warning"]))
    page = page.replace("{offline_and_error}", str(overview["offline"] + overview["error"]))
    page = page.replace("{need_update}", str(overview["need_update"]))
    page = page.replace("{failed_updates}", str(overview["failed_updates"]))
    page = page.replace("{total_rub}", total_rub_text)
    page = page.replace("{daily_loss_rub}", loss_rub_text)
    page = page.replace("{usd_rate}", usd_rate)
    page = page.replace("{eur_rate}", eur_rate)
    page = page.replace("{charts_html}", "\n".join(cards))
    return HTMLResponse(content=page)


@router.get("/chart-img/{index}")
def chart_image(index: int, db: Session = Depends(get_db)):
    charts = load_charts()
    if index < 0 or index >= len(charts):
        return Response(status_code=404)
    img = draw_chart(charts[index], db)
    return Response(content=img, media_type="image/png")


@router.post("/delete-chart/{index}")
def remove_chart(index: int):
    delete_chart(index)
    return RedirectResponse(url="/dashboard", status_code=303)


@router.get("/updates", response_class=HTMLResponse)
def updates_page(status: str = "ALL", db: Session = Depends(get_db)):
    statuses = [
        ("ALL", "Все статусы"),
        ("PENDING", "Ожидает"),
        ("FAILED", "Ошибка"),
        ("DOWNLOADING", "Загрузка"),
        ("INSTALLING", "Установка"),
        ("UP_TO_DATE", "Актуальна"),
    ]
    status_names = {
        "PENDING": "Ожидает",
        "FAILED": "Ошибка",
        "DOWNLOADING": "Загрузка",
        "INSTALLING": "Установка",
        "UP_TO_DATE": "Актуальна",
    }
    options = []
    for code, label in statuses:
        selected = " selected" if status == code else ""
        options.append(f'<option value="{code}"{selected}>{label}</option>')
    query = db.query(Terminal)
    if status != "ALL":
        query = query.filter(Terminal.update_status == status)
    terminals = query.order_by(Terminal.terminal_id.asc()).all()
    rows = []
    for t in terminals:
        status_ru = status_names.get(t.update_status, t.update_status)
        if t.update_status == "UP_TO_DATE":
            badge = f'<span class="badge badge-ok">{status_ru}</span>'
            action = '<span class="muted">Актуальна</span>'
        else:
            badge_class = "badge-err" if t.update_status == "FAILED" else "badge-warn"
            badge = f'<span class="badge {badge_class}">{status_ru}</span>'
            action = (
                f'<form action="/updates/{t.terminal_id}" method="post">'
                f'  <button type="submit" class="btn btn-small">Отправить обновление</button>'
                f'</form>'
            )
        rows.append(
            f'<tr>'
            f'  <td><strong>{t.terminal_id}</strong><div class="muted">{t.merchant_name}</div></td>'
            f'  <td>{t.city}<div class="muted">{t.address}</div></td>'
            f'  <td>{t.vendor} {t.model}</td>'
            f'  <td>{t.current_firmware}</td>'
            f'  <td>{t.target_firmware}</td>'
            f'  <td>{badge}</td>'
            f'  <td>{action}</td>'
            f'</tr>'
        )
    page = read_html("updates.html")
    page = page.replace("{status_options}", "\n".join(options))
    page = page.replace("{rows_html}", "\n".join(rows))
    return HTMLResponse(content=page)


@router.post("/updates/{terminal_id}")
def update_terminal(terminal_id: str, db: Session = Depends(get_db)):
    update_single_terminal(db, terminal_id)
    return RedirectResponse(url="/updates", status_code=303)


def _fill_initial_logs(db):  # наполняем журнал реальными событиями из терминалов, если в нём только старт
    if db.query(AuditEvent).count() > 1:
        return
    offline_list = db.query(Terminal).filter(Terminal.status.in_(["OFFLINE", "ERROR"])).limit(5).all()
    for t in offline_list:
        db.add(AuditEvent(
            timestamp=t.last_heartbeat,
            event_type="Потеря связи",
            description=f"Терминал {t.terminal_id} ({t.city}, {t.merchant_name}) перешёл в статус {t.status}",
            severity="ERROR",
        ))
    failed_list = db.query(Terminal).filter(Terminal.update_status == "FAILED").limit(4).all()
    for t in failed_list:
        db.add(AuditEvent(
            timestamp=t.last_heartbeat,
            event_type="Ошибка обновления",
            description=f"Сбой установки {t.target_firmware} на {t.terminal_id} ({t.connection_type})",
            severity="WARNING",
        ))
    updated_list = (
        db.query(Terminal)
        .filter(Terminal.update_status == "UP_TO_DATE", Terminal.last_update_date.isnot(None))
        .order_by(Terminal.last_update_date.desc())
        .limit(4)
        .all()
    )
    for t in updated_list:
        db.add(AuditEvent(
            timestamp=t.last_update_date,
            event_type="Обновление ПО",
            description=f"Терминал {t.terminal_id} обновлён до {t.current_firmware}",
            severity="INFO",
        ))
    db.commit()


@router.get("/logs", response_class=HTMLResponse)
def logs_page(severity: str = "ALL", db: Session = Depends(get_db)):
    _fill_initial_logs(db)
    levels = [
        ("ALL", "Все события"),
        ("INFO", "Информация"),
        ("WARNING", "Предупреждения"),
        ("ERROR", "Ошибки"),
    ]
    options = []
    for code, label in levels:
        selected = " selected" if severity == code else ""
        options.append(f'<option value="{code}"{selected}>{label}</option>')
    query = db.query(AuditEvent)
    if severity != "ALL":
        query = query.filter(AuditEvent.severity == severity)
    events = query.order_by(AuditEvent.timestamp.desc()).limit(50).all()
    severity_ru = {
        "INFO": ("Информация", "badge-ok"),
        "WARNING": ("Предупреждение", "badge-warn"),
        "ERROR": ("Ошибка", "badge-err"),
    }
    rows = []
    for e in events:
        label, badge_class = severity_ru.get(e.severity, (e.severity, "badge-warn"))
        ts = e.timestamp.strftime("%d.%m.%Y %H:%M:%S")
        rows.append(
            f'<tr>'
            f'  <td class="muted">{ts}</td>'
            f'  <td><strong>{e.event_type}</strong></td>'
            f'  <td>{e.description}</td>'
            f'  <td><span class="badge {badge_class}">{label}</span></td>'
            f'</tr>'
        )
    page = read_html("logs.html")
    page = page.replace("{severity_options}", "\n".join(options))
    page = page.replace("{rows_html}", "\n".join(rows))
    return HTMLResponse(content=page)


@router.get("/create-chart", response_class=HTMLResponse)
def create_chart_page():
    return HTMLResponse(content=read_html("create_chart.html"))


@router.post("/create-chart")
async def create_chart(request: Request):
    text = (await request.body()).decode("utf-8")
    data = parse_qs(text)
    chart = {
        "title": data.get("title", ["Новый график"])[0].strip() or "Новый график",
        "chart_type": data.get("chart_type", ["bar"])[0].strip(),
        "group_col": data.get("group_col", ["city"])[0].strip(),
        "metric_type": data.get("metric_type", ["count"])[0].strip(),
        "x_label": data.get("x_label", [""])[0].strip(),
        "y_label": data.get("y_label", [""])[0].strip(),
    }
    add_chart(chart)
    return RedirectResponse(url="/dashboard", status_code=303)


app = FastAPI(title="Сайт мониторинга терминалов")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(router)