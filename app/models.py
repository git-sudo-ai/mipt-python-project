from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Terminal(Base):
    __tablename__ = "terminals"
    id = Column(Integer, primary_key=True, autoincrement=True)
    terminal_id = Column(String(32), unique=True, nullable=False)
    serial_number = Column(String(64), nullable=False)
    vendor = Column(String(64), nullable=False)
    model = Column(String(64), nullable=False)
    merchant_name = Column(String(128), default="Торговая точка")
    city = Column(String(64), nullable=False)
    address = Column(String(255), default="")
    latitude = Column(Float, default=55.7558)
    longitude = Column(Float, default=37.6173)
    connection_type = Column(String(32), default="4G_LTE")
    status = Column(String(32), nullable=False, default="ONLINE")
    last_heartbeat = Column(DateTime, default=datetime.now)
    cpu_temp_c = Column(Float, default=40.0)
    paper_roll_status = Column(String(32), default="OK")
    reader_errors_count = Column(Integer, default=0)
    daily_tx_count = Column(Integer, default=0)
    daily_tx_amount_rub = Column(Float, default=0.0)
    current_firmware = Column(String(64), default="v3.2.1-prod")
    target_firmware = Column(String(64), default="v3.2.2-release")
    update_status = Column(String(32), default="PENDING")
    last_update_date = Column(DateTime, nullable=True)
    update_tasks = relationship("UpdateTask", back_populates="terminal")

    def needs_update(self):
        return self.update_status != "UP_TO_DATE"

    def is_hot(self):
        return self.cpu_temp_c >= 55.0

    def to_dict(self):
        return {
            "terminal_id": self.terminal_id,
            "serial_number": self.serial_number,
            "vendor": self.vendor,
            "model": self.model,
            "merchant_name": self.merchant_name,
            "city": self.city,
            "address": self.address,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "status": self.status,
            "cpu_temp_c": self.cpu_temp_c,
            "paper_roll_status": self.paper_roll_status,
            "reader_errors_count": self.reader_errors_count,
            "daily_tx_count": self.daily_tx_count,
            "daily_tx_amount_rub": self.daily_tx_amount_rub,
            "current_firmware": self.current_firmware,
            "target_firmware": self.target_firmware,
            "update_status": self.update_status,
        }


class FirmwarePackage(Base):
    __tablename__ = "firmware_packages"
    id = Column(Integer, primary_key=True, autoincrement=True)
    version = Column(String(64), unique=True, nullable=False)
    vendor = Column(String(64), nullable=False)
    filename = Column(String(128), nullable=False)
    file_size_mb = Column(Float, default=15.0)
    release_notes = Column(Text, default="")
    is_critical = Column(Boolean, default=False)

    def to_dict(self):
        return {
            "id": self.id,
            "version": self.version,
            "vendor": self.vendor,
            "filename": self.filename,
            "file_size_mb": self.file_size_mb,
            "release_notes": self.release_notes,
            "is_critical": self.is_critical,
        }


class UpdateTask(Base):
    __tablename__ = "update_tasks"
    id = Column(Integer, primary_key=True, autoincrement=True)
    terminal_id = Column(Integer, ForeignKey("terminals.id"), nullable=False)
    from_version = Column(String(64), nullable=False)
    target_version = Column(String(64), nullable=False)
    status = Column(String(32), default="SUCCESS")
    started_at = Column(DateTime, default=datetime.now)
    initiated_by = Column(String(64), default="admin")
    terminal = relationship("Terminal", back_populates="update_tasks")


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.now)
    event_type = Column(String(64), nullable=False)
    description = Column(String(255), nullable=False)
    severity = Column(String(32), default="INFO")
