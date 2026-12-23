# app/routers/auth.py

from fastapi import APIRouter, Depends, HTTPException, status

router = APIRouter(tags=['auth'])