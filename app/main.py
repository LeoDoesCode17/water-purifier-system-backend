from fastapi import FastAPI, Depends
from core.database import init_db
from routers import auth

app = FastAPI(dependencies=[Depends(init_db, scope='lifespan')])
app.include_router(auth.router)

@app.get("/")
def read_root():
    return {"Hello": "World"}
