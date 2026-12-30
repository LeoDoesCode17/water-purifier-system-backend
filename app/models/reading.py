# app/models/reading.py
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, SmallInteger, REAL
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ReadingBase(SQLModel):
    state_machine: int = Field(sa_type=SmallInteger)
    ph: Optional[float] = Field(default=None, sa_type=REAL)
    tds_ppm: Optional[float] = Field(default=None, sa_type=REAL)
    turbidity_voltage: Optional[float] = Field(default=None, sa_type=REAL)
    temperature_celcius: Optional[float] = Field(default=None, sa_type=REAL)
    is_motor_gear_on: bool = Field(default=False, sa_type=Boolean)
    is_pump_1_on: bool = Field(default=False, sa_type=Boolean)
    is_pump_2_on: bool = Field(default=False, sa_type=Boolean)
    is_valve_open: bool = Field(default=False, sa_type=Boolean)


class Reading(ReadingBase, table=True):
    __tablename__ = "readings"

    session_id: uuid.UUID = Field(
        sa_column_kwargs={"nullable": False},
        foreign_key="sessions.id",
        primary_key=True,
        ondelete="CASCADE",
    )
    recorded_at: datetime = Field(
        primary_key=True,
        sa_type=DateTime(timezone=True),
    )
    received_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
    )


class ReadingCreate(ReadingBase):
    session_id: uuid.UUID
    recorded_at: Optional[datetime] = None
    received_at: Optional[datetime] = None


class ReadingPublic(ReadingBase):
    session_id: uuid.UUID
    recorded_at: datetime
    received_at: datetime