import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.admin import setup_admin
from app.errors import Conflict, Forbidden, Invalid, NotFound
from app.live import hub
from app.logs import RequestLogMiddleware, setup_logging
from app.routers import auth, catalog, events, live, me, registrations, system
from app.settings import settings

setup_logging(settings)

TAGS = [
    {"name": "Мероприятия", "description": "Афиша: создание, просмотр, изменение и удаление."},
    {"name": "Записи", "description": "Запись студентов на мероприятия."},
    {"name": "Вход", "description": "Регистрация, вход и выход. Сессия хранится в cookie `session`."},
    {"name": "Реальное время", "description": "Потоки Server-Sent Events."},
    {"name": "Справочники", "description": "Клубы и аудитории."},
    {"name": "Служебное", "description": "Проверка, что сервис жив."},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    listener = asyncio.create_task(hub.listen())
    yield
    listener.cancel()


app = FastAPI(
    lifespan=lifespan,
    title="WEB-ОИС API",
    description="API студенческой афиши мероприятий. Бизнес-правила BR-1…BR-11 — в docs/tz.md.",
    version="0.6.0",
    openapi_tags=TAGS,
)

app.add_middleware(RequestLogMiddleware)


@app.exception_handler(NotFound)
async def not_found_handler(request: Request, exc: NotFound):
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": exc.detail},
    )


@app.exception_handler(Forbidden)
async def forbidden_handler(request: Request, exc: Forbidden):
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={"detail": exc.detail},
    )


@app.exception_handler(Conflict)
async def conflict_handler(request: Request, exc: Conflict):
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": exc.detail},
    )


@app.exception_handler(Invalid)
async def invalid_handler(request: Request, exc: Invalid):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": exc.detail},
    )


app.include_router(system.router)
app.include_router(catalog.router)
app.include_router(events.router)
app.include_router(auth.router)
app.include_router(registrations.router)
app.include_router(me.router)
app.include_router(live.router)

setup_admin(app)