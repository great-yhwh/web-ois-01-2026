from datetime import datetime, timezone
from typing import Annotated, Callable

from fastapi import Depends

from app.db import SessionDep
from app.services.events import EventService
from app.services.registrations import RegistrationService
from app.uow import UnitOfWork


def get_clock() -> Callable[[], datetime]:
    return lambda: datetime.now(timezone.utc)


ClockDep = Annotated[Callable[[], datetime], Depends(get_clock)]


def get_uow(session: SessionDep) -> UnitOfWork:
    return UnitOfWork(session)


UowDep = Annotated[UnitOfWork, Depends(get_uow)]


def get_event_service(uow: UowDep, clock: ClockDep) -> EventService:
    return EventService(uow=uow, now=clock)


def get_registration_service(uow: UowDep, clock: ClockDep) -> RegistrationService:
    return RegistrationService(uow=uow, now=clock)


EventServiceDep = Annotated[EventService, Depends(get_event_service)]
RegistrationServiceDep = Annotated[RegistrationService, Depends(get_registration_service)]
