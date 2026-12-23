from fastapi import FastAPI, Depends
from app.core.database import init_db
from app.routers import auth, user

app = FastAPI(dependencies=[Depends(init_db, scope='lifespan')])
app.include_router(auth.router)
app.include_router(user.router)
