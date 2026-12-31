# app/routers/purifier_session.py

from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import SessionDep, get_current_user
from app.models.purifier_session import PurifierSession, PurifierSessionPublic, PurifierSessionStatus
import app.repositories.purifier_session as repository

router = APIRouter(prefix="/purifier-sessions", tags=["purifier-sessions"])


@router.get(
    "/mac_address/{mac_address}",
    response_model=list[PurifierSessionPublic],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(get_current_user)],
)
async def get_purifier_sessions_by_mac_and_status(
    mac_address: str,
    session: SessionDep,
    status_filter: Annotated[
        PurifierSessionStatus,
        Query(alias="status", description="Filter sessions by status"),
    ] = PurifierSessionStatus.RUNNING,
    offset: int = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return repository.get_by_mac_and_status(
        db=session,
        mac_address=mac_address,
        status=status_filter,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{session_id}",
    response_model=PurifierSessionPublic,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(get_current_user)],
)
async def get_purifier_session_by_id(session_id: uuid.UUID, session: SessionDep):
    return repository.get_by_id(db=session, session_id=session_id)
