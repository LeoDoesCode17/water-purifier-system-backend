# app/repositories/reading.py

from datetime import datetime, timezone
import logging
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models.reading import Reading

logger = logging.getLogger(__name__)


def _parse_uuid(value: Any) -> UUID:
    if isinstance(value, UUID):
        return value
    return UUID(str(value))


def _parse_iso_datetime(value: Any) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def create_reading(
    db: Session,
    fields: dict[str, Any],
    *,
    received_at: Optional[datetime] = None,
    ignore_duplicates: bool = True,
) -> Optional[Reading]:
    raw_session_id = fields.get("session_id")
    if not raw_session_id:
        raise ValueError("Missing required 'session_id' in reading payload")
    session_id = _parse_uuid(raw_session_id)

    now = datetime.now(timezone.utc)
    arrival_time = received_at or now
    recorded_at = _parse_iso_datetime(fields.get("recorded_at")) or arrival_time

    if "state_machine" not in fields or fields["state_machine"] is None:
        raise ValueError("Missing required 'state_machine' in reading payload")

    row = {
        "session_id": session_id,
        "recorded_at": recorded_at,
        "received_at": arrival_time,
        "state_machine": int(fields["state_machine"]),
        "ph": fields.get("ph"),
        "tds_ppm": fields.get("tds_ppm"),
        "turbidity_voltage": fields.get("turbidity_voltage"),
        "temperature_celcius": fields.get("temperature_celcius"),
        "is_motor_gear_on": bool(fields.get("is_motor_gear_on", False)),
        "is_pump_1_on": bool(fields.get("is_pump_1_on", False)),
        "is_pump_2_on": bool(fields.get("is_pump_2_on", False)),
        "is_valve_open": bool(fields.get("is_valve_open", False)),
    }

    try:
        if ignore_duplicates:
            stmt = (
                pg_insert(Reading)
                .values(**row)
                .on_conflict_do_nothing(index_elements=["session_id", "recorded_at"])
                .returning(
                    Reading.session_id,
                    Reading.recorded_at,
                    Reading.received_at,
                )
            )
            inserted = db.exec(stmt).mappings().first()
            db.commit()
            if inserted is None:
                return None
            return Reading.model_validate(row)

        reading = Reading.model_validate(row)
        db.add(reading)
        db.commit()
        db.refresh(reading)
        return reading
    except IntegrityError:
        db.rollback()
        logger.warning(
            "IntegrityError inserting reading for session %s at %s",
            session_id,
            recorded_at.isoformat(),
        )
        raise
    except Exception:
        db.rollback()
        raise
