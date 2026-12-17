from datetime import datetime

from sqlalchemy.exc import SQLAlchemyError

from app.models import AuditEvent, Terminal, UpdateTask


def update_single_terminal(
    db, terminal_id, target_version=None, operator="admin"
):  # обновление терминала
    terminal = db.query(Terminal).filter(Terminal.terminal_id == terminal_id).first()
    if not terminal:
        return False, "Терминал не найден"
    new_version = target_version or terminal.target_firmware
    if (
        terminal.update_status == "UP_TO_DATE"
        and terminal.current_firmware == new_version
    ):
        return False, f"Терминал {terminal.terminal_id} уже на версии {new_version}"
    now = datetime.now()
    task = UpdateTask(
        terminal_id=terminal.id,
        from_version=terminal.current_firmware,
        target_version=new_version,
        status="SUCCESS",
        started_at=now,
        initiated_by=operator,
    )
    terminal.current_firmware = new_version
    terminal.target_firmware = new_version
    terminal.update_status = "UP_TO_DATE"
    terminal.last_update_date = now
    event = AuditEvent(
        event_type="UPDATE_SUCCESS",
        description=f"Терминал {terminal.terminal_id} обновлён до {new_version}.",
        severity="INFO",
    )
    try:
        db.add(task)
        db.add(event)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        return False, "Ошибка сохранения в базу данных"
    return True, f"Прошивка {new_version} установлена на {terminal.terminal_id}"
