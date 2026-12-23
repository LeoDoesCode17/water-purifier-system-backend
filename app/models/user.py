# app/models/user.py
from datetime import datetime
import uuid
from sqlalchemy import Column, DateTime, func, text
from sqlmodel import Field, SQLModel


class UserBase(SQLModel):
    email: str = Field(index=True, unique=True)
    name: str
    username: str = Field(index=True, unique=True)


class User(UserBase, table=True):
    __tablename__ = "users"

    id: uuid.UUID | None = Field(
        default=None,
        primary_key=True,
        sa_column_kwargs={"server_default": text("gen_random_uuid()")},
    )
    hashed_password: str
    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        ),
    )


class UserPublic(UserBase):
    id: uuid.UUID
    created_at: datetime


class UserCreate(UserBase):
    password: str


class UserUpdate(SQLModel):
    name: str | None = None
    email: str | None = Field(default=None, unique=True)
    password: str | None = None
