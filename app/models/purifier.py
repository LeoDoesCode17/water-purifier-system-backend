# app/models/purifier.py
from datetime import datetime
import uuid
from sqlalchemy import Column, DateTime, func, text, ForeignKey
from sqlmodel import Field, SQLModel


class Purifier(SQLModel, table=True):
    __tablename__ = "purifiers"
    id: uuid.UUID | None = Field(
        default=None,
        primary_key=True,
        sa_column_kwargs={"server_default": text("gen_random_uuid()")},
    )
    user_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(
            ForeignKey("users.id", ondelete="SET NULL"),
            index=True,
            nullable=True,
        ),
    )
    name: str | None = Field(default=None) #user defined
    description: str | None = Field(default=None) #user defined
    mac_address: str = Field(unique=True, min_length=17, max_length=17)
    firmware_version: str = Field(
        default="v1.0.0",
        sa_column_kwargs={"server_default": text("'v1.0.0'")},
    )
    is_deleted: bool = Field(
        default=False,
        sa_column_kwargs={"server_default": text("false"), "nullable": False},
    )
    claimed_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        ),
    )

class PurifierPublic(SQLModel):
    id: uuid.UUID
    mac_address: str
    firmware_version: str
    is_deleted: bool
    claimed_at: datetime | None = None    
    name: str | None = None 
    description: str | None = None 

class PurifierCreate(SQLModel):
    mac_address: str

class PurifierUpdate(SQLModel):
    is_deleted: bool | None = None
    name: str | None = None
    description: str | None = None
    firmware_version: str | None = None

class PurifierClaim(SQLModel):
    mac_address: str
    name: str | None = None
    description: str | None = None