# app/routers/purifier.py

from typing import Annotated
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.models.purifier import (
    Purifier,
    PurifierClaim,
    PurifierCreate,
    PurifierUpdate,
    PurifierPublic,
)
from app.core.deps import SessionDep, get_current_user
import app.repositories.purifier as repository

router = APIRouter(prefix="/purifiers", tags=["purifiers"])


@router.post(
    "/", response_model=PurifierPublic, dependencies=[Depends(get_current_user)]
)
async def create_purifier(purifier: PurifierCreate, session: SessionDep):
    return repository.create_purifier(session=session, purifier_in=purifier)


@router.get(
    "/",
    response_model=list[PurifierPublic],
    dependencies=[Depends(get_current_user)],
    status_code=status.HTTP_200_OK,
)
async def get_purifiers(
    session: SessionDep,
    offset: int = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
):
    return repository.get(
        limit=limit,
        offset=offset,
        session=session,
    )


@router.get(
    "/{purifier_id}",
    response_model=PurifierPublic,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(get_current_user)],
)
async def get_purifier_by_id(purifier_id: uuid.UUID, session: SessionDep):
    return repository.get_by_id(session=session, purifier_id=purifier_id)


@router.get(
    "/mac_address/{mac_address}",
    response_model=PurifierPublic,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(get_current_user)],
)
async def get_purifier_by_mac_address(mac_address: str, session: SessionDep):
    return repository.get_by_mac_address(session=session, mac_address=mac_address)


@router.patch(
    "/{purifier_id}",
    response_model=PurifierPublic,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(get_current_user)],
)
async def update_purifier(
    purifier_id: uuid.UUID, purifier_in: PurifierUpdate, session: SessionDep
):
    return repository.update(session, purifier_id, purifier_in)


@router.patch(
    "/claim/{user_id}",
    response_model=PurifierPublic,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(get_current_user)],
)
async def claim_purifier(
    user_id: uuid.UUID, purifier_claim: PurifierClaim, session: SessionDep
):
    return repository.claim(session, user_id, purifier_claim)


@router.get(
    "/owned/{user_id}",
    response_model=list[Purifier],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(get_current_user)],
)
async def get_owned_purifier(
    user_id: uuid.UUID,
    session: SessionDep,
    offset: int = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
):
    return repository.get_owned(session, user_id, offset, limit)
