# routers/user.py
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

import app.repositories.user as crud
from app.core.deps import CurrentUser, SessionDep, get_current_user
from app.models.user import UserCreate, UserPublic, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


# Public: registration must work without a token.
@router.post("/", response_model=UserPublic, status_code=201)
def create_user(user: UserCreate, session: SessionDep):
    return crud.create_user(session=session, user_in=user)


# "/me" must be declared before "/{user_id}", otherwise "me" is matched as a
# user_id and fails UUID validation with a 422.
@router.get("/me", response_model=UserPublic)
def read_users_me(current_user: CurrentUser):
    return current_user


@router.get(
    "/",
    response_model=list[UserPublic],
    dependencies=[Depends(get_current_user)],
)
def read_users(
    session: SessionDep,
    offset: int = 0,
    limit: Annotated[int, Query(le=100)] = 100,
):
    return crud.get_users(session=session, offset=offset, limit=limit)


@router.get(
    "/username/{username}",
    response_model=UserPublic,
    dependencies=[Depends(get_current_user)],
)
def read_user_by_username(username: str, session: SessionDep):
    db_user = crud.get_by_username(session=session, username=username)
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user


@router.get(
    "/{user_id}",
    response_model=UserPublic,
    dependencies=[Depends(get_current_user)],
)
def read_user(user_id: uuid.UUID, session: SessionDep):
    db_user = crud.get_user_by_id(session=session, user_id=user_id)
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user


@router.patch("/{user_id}", response_model=UserPublic)
def update_user(
    user_id: uuid.UUID,
    user: UserUpdate,
    session: SessionDep,
    current_user: CurrentUser,
):
    # A user may only modify their own account.
    if user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not allowed to modify this user")
    return crud.update_user(session=session, db_user=current_user, user_in=user)
