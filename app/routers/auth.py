# app/routers/auth.py

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import select, update

from app.core.auth import authenticate_user, issue_token_pair
from app.core.deps import SessionDep
from app.core.security import hash_refresh_token
from app.models.auth import RefreshToken, RefreshTokenRequest, TokenPair

from datetime import datetime, timezone

router = APIRouter(tags=["auth"])


@router.post("/token")
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: SessionDep,
) -> TokenPair:
    user = authenticate_user(
        session=session, username=form_data.username, password=form_data.password
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    pair = issue_token_pair(session=session, user_id=user.id)
    session.commit()
    return pair


@router.post("/refresh", response_model=TokenPair)
async def refresh_token(body: RefreshTokenRequest, session: SessionDep) -> TokenPair:
    token_hash = hash_refresh_token(body.refresh_token)
    db_refresh_token = session.exec(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).first()

    if not db_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    # if already revoked signals replay/theft: revoke all sessions of this user
    if db_refresh_token.revoked:
        session.exec(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == db_refresh_token.user_id,
                RefreshToken.revoked == False,
            )
            .values(revoked=True)
        )
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token already used; please log in again",
        )

    expires_at = db_refresh_token.expires_at
    if not expires_at.tzinfo:
        expires_at = expires_at.replace(datetime.UTC)

    # refresh token is expired
    if expires_at <= datetime.now(timezone.utc):
        db_refresh_token.revoked = True
        session.add(db_refresh_token)
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired"
        )

    # Rotate: revoke the submitted token and issue a fresh pair
    db_refresh_token.revoked = True
    session.add(db_refresh_token)
    pair = issue_token_pair(session=session, user_id=db_refresh_token.user_id)
    session.commit()
    return pair

@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(body: RefreshTokenRequest, session: SessionDep) -> dict[str, str]:
    token_hash = hash_refresh_token(body.refresh_token)

    db_refresh_token = session.exec(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).first()

    if db_refresh_token and not db_refresh_token.revoked:
        db_refresh_token.revoked = True
        session.add(db_refresh_token)
        session.commit()

    return {"message": "Successfully logged out"}

