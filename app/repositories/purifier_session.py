from datetime import datetime, timezone
import logging
from typing import Any
from uuid import UUID
import uuid

from fastapi import HTTPException, status

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select, update, col

from app.exceptions.purifier_session import PurifierSessionNotFoundError
from app.models.purifier_session import PurifierSession, PurifierSessionStatus
from app.repositories import purifier

logger = logging.getLogger(__name__)

UPDATABLE_FIELDS = {
    "model_version",
    "started_at",
    "ended_at",
    "status",
    "initial_ph",
    "initial_tds_ppm",
    "initial_turbidity_ntu",
    "initial_turbidity_voltage",
    "initial_distance_cm",
    "initial_temperature_celcius",
    "volume_liter",
    "predicted_dose_gram",
    "mixing_duration_min",
    "settling_duration_min",
    "final_ph",
    "final_tds_ppm",
    "final_turbidity_ntu",
    "final_turbidity_voltage",
    "final_distance_cm",
    "final_temperature_celcius",
    "is_finished",
}


def get_by_id(db: Session, session_id: uuid.UUID):
    db_purifier_session = db.exec(
        select(PurifierSession).where(PurifierSession.id == session_id)
    ).first()

    if not db_purifier_session:
        raise PurifierSessionNotFoundError(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not found purifier session with given id",
            error_code="PURIFIER_SESSION_ERROR",
        )

    return db_purifier_session


def get_by_mac_and_status(
    db: Session,
    mac_address: str,
    status: PurifierSessionStatus,
    *,
    limit: int = 20,
    offset: int = 0,
) -> list[PurifierSession]:
    db_purifier = purifier.get_by_mac_address(session=db, mac_address=mac_address)
    statement = (
        select(PurifierSession)
        .where(
            PurifierSession.purifier_id == db_purifier.id,
            PurifierSession.status == status.value,
        )
        .order_by(col(PurifierSession.started_at).desc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.exec(statement).all())


def _parse_uuid(value: Any) -> UUID:
    if isinstance(value, UUID):
        return value
    return UUID(str(value))


def upsert_purifier_session(
    db: Session,
    fields: dict[str, Any],
    mac_address: str | None = None,
    *,
    supersede_stale_running: bool = True,
) -> PurifierSession:
    raw_session_id = fields.get("session_id")
    if not raw_session_id:
        raise ValueError("Missing required 'session_id' in purifier session payload")
    session_id = _parse_uuid(raw_session_id)

    resolved_mac = mac_address or fields.get("mac_address")
    if not resolved_mac:
        raise ValueError("Missing required 'mac_address' for purifier session upsert")

    values = {
        k: v for k, v in fields.items() if k in UPDATABLE_FIELDS and v is not None
    }
    if "status" in values and isinstance(values["status"], PurifierSessionStatus):
        values["status"] = values["status"].value

    db_purifier = purifier.get_by_mac_address(session=db, mac_address=resolved_mac)

    statement = select(PurifierSession).where(PurifierSession.id == session_id)
    db_purifier_session = db.exec(statement).first()

    try:
        if db_purifier_session:
            db_purifier_session.sqlmodel_update(values)
            db.add(db_purifier_session)
            db.commit()
            db.refresh(db_purifier_session)
            return db_purifier_session

        incoming_status = values.get("status", PurifierSessionStatus.RUNNING.value)
        is_finished = values.get("is_finished")
        if is_finished is None:
            is_finished = incoming_status != PurifierSessionStatus.RUNNING.value
            values["is_finished"] = is_finished

        if (
            incoming_status == PurifierSessionStatus.RUNNING.value
            and supersede_stale_running
        ):
            now = datetime.now(timezone.utc)
            db.exec(
                update(PurifierSession)
                .where(
                    PurifierSession.purifier_id == db_purifier.id,
                    PurifierSession.status == PurifierSessionStatus.RUNNING.value,
                    PurifierSession.id != session_id,
                )
                .values(
                    status=PurifierSessionStatus.INTERRUPTED.value,
                    is_finished=True,
                    ended_at=now,
                )
            )

        values["id"] = session_id
        values["purifier_id"] = db_purifier.id
        db_purifier_session = PurifierSession.model_validate(values)

        db.add(db_purifier_session)
        db.commit()
        db.refresh(db_purifier_session)
        return db_purifier_session

    except IntegrityError:
        db.rollback()
        logger.warning(
            "IntegrityError while upserting session %s for purifier %s",
            session_id,
            db_purifier.id,
        )
        raise
    except Exception:
        db.rollback()
        raise
