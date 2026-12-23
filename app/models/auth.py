# app/models/auth.py
from sqlmodel import SQLModel, Field
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import text


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Token(SQLModel):
    access_token: str
    token_type: str

class RefreshToken(SQLModel, table=True):
    __tablename__ = "refresh_tokens"
    id: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
        sa_column_kwargs={"server_default": text("gen_random_uuid()")}
    )
    user_id: UUID = Field(foreign_key="users.id", index=True)
    token_hash: str = Field(index=True, unique=True, max_length=64) # why using max_length on hashed_token?
    revoked: bool = Field(default=False)
    expires_at: datetime
    created_at: datetime = Field(default_factory=utcnow)

class TokenPair(SQLModel):
    access_token: str
    refresh_token: str
    token_type: str

class RefreshTokenRequest(SQLModel):
    refresh_token: str
