from fastapi import FastAPI, Depends
import asyncio
from contextlib import asynccontextmanager
from app.core.database import init_db
from app.core.exception import register_exception_handlers
from app.routers import auth, user, purifier, purifier_session
from app.core.mqtt import mqtt_listener
from app.core.logger import init_logger

init_logger()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Start mqtt_listener() in the background when FastAPI boots
    task = asyncio.create_task(mqtt_listener())

    yield  # FastAPI handles HTTP/WebSocket requests while the task runs

    # 2. Cleanly cancel the background task when FastAPI shuts down
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(dependencies=[Depends(init_db, scope="lifespan")], lifespan=lifespan)

register_exception_handlers(app)

app.include_router(auth.router)
app.include_router(user.router)
app.include_router(purifier.router)
app.include_router(purifier_session.router)
