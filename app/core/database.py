# app/core/database.py

from fastapi import Depends
from sqlmodel import Session, SQLModel, create_engine

POSTGRE_URL = "postgresql+psycopg://admin:password@localhost:5432/mydb"
engine = create_engine(POSTGRE_URL)


def init_db():
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
