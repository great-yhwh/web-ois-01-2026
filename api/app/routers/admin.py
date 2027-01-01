from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.auth import CurrentUser
from app.db import SessionDep
from app.errors import Forbidden
from app.models import User
from app.outbox import get_outbox_stats
from app.schemas import ErrorResponse, OutboxStats

router = APIRouter(prefix="/api/admin", tags=["Администрирование"])

FORBIDDEN = {
    status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse, "description": "Не выполнен вход"},
    status.HTTP_403_FORBIDDEN: {"model": ErrorResponse, "description": "Доступ только для администраторов"},
}


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise Forbidden("Доступ только для администраторов")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


@router.get(
    "/outbox-stats",
    response_model=OutboxStats,
    responses=FORBIDDEN,
    summary="Статистика очереди исходящих сообщений",
)
def get_stats(user: AdminUser, session: SessionDep) -> dict:
    return get_outbox_stats(session)