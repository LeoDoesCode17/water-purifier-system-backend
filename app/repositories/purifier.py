# app/repositories/purifier.py
import uuid
from sqlmodel import Session, select

from app.models.purifier import (
    Purifier,
    PurifierClaim,
    PurifierCreate,
    PurifierPublic,
    PurifierUpdate,
)

from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status

from datetime import datetime, timezone

from app.models.user import User

from app.exceptions.purifier import (
    PurifierMACDuplicateError,
    PurifierNotFoundError,
    PurifierDataIntegrityError,
    PurifierAlreadyClaimedError,
)

from app.exceptions.user import UserNotFoundError


def _normalize_mac(mac_address: str) -> str:
    return mac_address.strip().upper()


def create_purifier(session: Session, purifier_in: PurifierCreate) -> PurifierPublic:
    normalized_mac = _normalize_mac(purifier_in.mac_address)
    try:
        db_purifier = session.exec(
            select(Purifier).where(
                Purifier.mac_address == normalized_mac, Purifier.is_deleted.is_(False)
            )
        ).first()

        if db_purifier:
            raise PurifierMACDuplicateError(
                status_code=status.HTTP_409_CONFLICT,
                message="Purifier with this MAC address already exists",
                error_code="PURIFIER_ERROR",
            )

        payload = purifier_in.model_dump()
        payload["mac_address"] = normalized_mac

        db_purifier = Purifier.model_validate(payload)
        session.add(db_purifier)
        session.commit()
        session.refresh(db_purifier)
        return db_purifier
    except IntegrityError:
        raise PurifierDataIntegrityError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            message="Purifier data integrity error when create",
            error_code="PURIFIER_ERROR",
        )


def get(session: Session, offset: int = 0, limit: int = 100) -> list[Purifier]:
    statement = (
        select(Purifier)
        .where(Purifier.is_deleted.is_(False))
        .offset(offset)
        .limit(limit)
    )
    db_purifiers = list(session.exec(statement).all())
    if not db_purifiers:
        raise PurifierNotFoundError(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not found any purifiers",
            error_code="PURIFIER_ERROR",
        )
    return db_purifiers


def get_by_id(session: Session, purifier_id: uuid.UUID) -> Purifier:
    db_purifier = session.exec(
        select(Purifier).where(
            Purifier.id == purifier_id, Purifier.is_deleted.is_(False)
        )
    ).first()

    if not db_purifier:
        raise PurifierNotFoundError(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not found purifier with given id",
            error_code="PURIFIER_ERROR",
        )

    return db_purifier


def get_by_mac_address(session: Session, mac_address: str) -> Purifier:
    normalized_mac = _normalize_mac(mac_address=mac_address)
    db_purifier = session.exec(
        select(Purifier).where(
            Purifier.mac_address == normalized_mac, Purifier.is_deleted.is_(False)
        )
    ).first()

    if not db_purifier:
        raise PurifierNotFoundError(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not found purifier with given mac address",
            error_code="PURIFIER_ERROR",
        )

    return db_purifier


def get_owned(
    session: Session, user_id: uuid.UUID, offset: int = 0, limit: int = 100
) -> list[Purifier]:
    statement = (
        select(Purifier)
        .where(Purifier.user_id == user_id, Purifier.is_deleted.is_(False))
        .offset(offset)
        .limit(limit)
    )
    db_purifiers = list(session.exec(statement).all())
    if not db_purifiers:
        raise PurifierNotFoundError(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not owned any purifiers",
            error_code="PURIFIER_ERROR",
        )
    return db_purifiers


def claim(
    session: Session, user_id: uuid.UUID, purifier_claim_in: PurifierClaim
) -> Purifier:
    try:
        db_user = session.get(User, user_id)
        if not db_user:
            raise UserNotFoundError(
                status_code=status.HTTP_404_NOT_FOUND,
                message="User not found",
                error_code="USER_ERROR",
            )

        normalized_mac = _normalize_mac(purifier_claim_in.mac_address)
        db_purifier = session.exec(
            select(Purifier).where(
                Purifier.mac_address == normalized_mac,
                Purifier.is_deleted.is_(False),
            )
        ).first()

        if not db_purifier:
            raise PurifierNotFoundError(
                status_code=status.HTTP_404_NOT_FOUND,
                message="Purifier is not found",
            )

        if db_purifier.user_id is not None:
            raise PurifierAlreadyClaimedError(
                status_code=status.HTTP_409_CONFLICT,
                message="Purifier is already claimed",
            )

        updated_fields: dict[str, object] = {
            "user_id": user_id,
            "claimed_at": db_purifier.claimed_at or datetime.now(timezone.utc),
        }

        if purifier_claim_in.name is not None:
            updated_fields["name"] = purifier_claim_in.name

        if purifier_claim_in.description is not None:
            updated_fields["description"] = purifier_claim_in.description

        db_purifier.sqlmodel_update(updated_fields)
        session.add(db_purifier)
        session.commit()
        session.refresh(db_purifier)
        return db_purifier
    except IntegrityError:
        raise PurifierDataIntegrityError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            message="Purifier data integrity error when claim",
            error_code="PURIFIER_ERROR",
        )


def update(
    session: Session, purifier_id: uuid.UUID, purifier_in: PurifierUpdate
) -> Purifier:
    db_purifier = get_by_id(session, purifier_id)
    try:
        purifier_data = purifier_in.model_dump(exclude_unset=True)
        db_purifier.sqlmodel_update(purifier_data)
        session.add(db_purifier)
        session.commit()
        session.refresh(db_purifier)
        return db_purifier
    except IntegrityError:
        raise PurifierDataIntegrityError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            message="Purifier data integrity error when update",
            error_code="PURIFIER_ERROR",
        )
