import os
from datetime import datetime

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import CSV_DATA_PATH, DATABASE_URL
from app.models import AuditEvent, Base, Terminal

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db():  # Открываем сессию БД для каждого запроса FastAPI и закрываем после ответа
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _parse_date(value):
    if pd.isna(value):
        return None
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def init_db():  # Создаём таблицы и заполняем их из CSV при первом запуске
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(Terminal).count() == 0 and os.path.exists(CSV_DATA_PATH):
            df = pd.read_csv(CSV_DATA_PATH)
            for _, row in df.iterrows():
                terminal = Terminal(
                    terminal_id=str(row["terminal_id"]).strip(),
                    serial_number=str(row["serial_number"]).strip(),
                    vendor=str(row["vendor"]).strip(),
                    model=str(row["model"]).strip(),
                    merchant_name=str(row["merchant_name"]).strip(),
                    city=str(row["city"]).strip(),
                    address=str(row["address"]).strip(),
                    latitude=float(row["latitude"]),
                    longitude=float(row["longitude"]),
                    connection_type=str(row["connection_type"]).strip(),
                    status=str(row["status"]).strip(),
                    last_heartbeat=_parse_date(row["last_heartbeat"]) or datetime.now(),
                    cpu_temp_c=float(row["cpu_temp_c"]),
                    paper_roll_status=str(row["paper_roll_status"]).strip(),
                    reader_errors_count=int(row["reader_errors_count"]),
                    daily_tx_count=int(row["daily_tx_count"]),
                    daily_tx_amount_rub=float(row["daily_tx_amount_rub"]),
                    current_firmware=str(row["current_firmware"]).strip(),
                    target_firmware=str(row["target_firmware"]).strip(),
                    update_status=str(row["update_status"]).strip(),
                    last_update_date=_parse_date(row["last_update_date"]),
                )
                db.add(terminal)
            db.commit()
        if db.query(AuditEvent).count() == 0:
            db.add(
                AuditEvent(
                    event_type="SYSTEM_START",
                    description="Сервер мониторинга запущен. Загружены терминалы из CSV.",
                    severity="INFO",
                )
            )
            db.commit()
    finally:
        db.close()
