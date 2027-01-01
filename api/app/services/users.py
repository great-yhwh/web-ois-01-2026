from sqlalchemy.exc import IntegrityError

from app.db import violated_constraint
from app.errors import Conflict
from app.models import User
from app.security import hash_password
from app.uow import UnitOfWork


class UserService:
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    def register(self, email: str, full_name: str, password: str) -> User:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
        )
        self.uow.session.add(user)
        try:
            self.uow.commit()
        except IntegrityError as exc:
            self.uow.session.rollback()
            if violated_constraint(exc) == "users_email_key":
                raise Conflict("Этот email уже зарегистрирован") from exc
            raise
        return user