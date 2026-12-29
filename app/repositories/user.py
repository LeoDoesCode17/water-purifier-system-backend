# app/repositories/user.py
import uuid
from sqlmodel import Session, select
from app.models.user import User, UserCreate, UserUpdate, User, UserPublic
from app.core.security import hash_password
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status
from app.exceptions.user import DuplicateUserError, UserNotFoundError


def create_user(session: Session, user_in: UserCreate) -> UserPublic:
    try:
        db_user = User.model_validate(
            user_in, update={"hashed_password": hash_password(user_in.password)}
        )
        session.add(db_user)
        session.commit()
        session.refresh(db_user)
        return db_user
    except IntegrityError:
        raise DuplicateUserError(
            status_code=status.HTTP_409_CONFLICT,
            message="Users with the email or username already exists",
            error_code="USER_ERROR",
        )


def get_users(session: Session, offset: int = 0, limit: int = 100) -> list[UserPublic]:
    statement = select(User).offset(offset).limit(limit)
    return list(session.exec(statement).all())


def get_user_by_id(session: Session, user_id: uuid.UUID) -> User | None:
    db_user = session.get(User, user_id)
    if not db_user:
        raise UserNotFoundError(
            status_code=status.HTTP_404_NOT_FOUND,
            message="User not found",
            error_code="USER_ERROR",
        )
    return db_user


def update_user(session: Session, db_user: User, user_in: UserUpdate) -> UserPublic:
    try:
        user_data = user_in.model_dump(exclude_unset=True)
        extra_data = {}
        if "password" in user_data:
            extra_data["hashed_password"] = hash_password(user_data.pop("password"))

        db_user.sqlmodel_update(user_data, update=extra_data)
        session.add(db_user)
        session.commit()
        session.refresh(db_user)
        return db_user
    except IntegrityError:
        raise DuplicateUserError(
            status_code=status.HTTP_409_CONFLICT,
            message="Users with the email or username already exists",
            error_code="USER_ERROR",
        )


def get_by_username(session: Session, username: str) -> User | None:
    statement = select(User).where(User.username == username)
    db_user = session.exec(statement).first()
    if not db_user:
        raise UserNotFoundError(
            status_code=status.HTTP_404_NOT_FOUND,
            message="User not found",
            error_code="USER_ERROR",
        )
    return db_user
