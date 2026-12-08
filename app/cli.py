import argparse
from getpass import getpass

from pydantic import ValidationError

from app.auth.schemas import RegisterRequest
from app.auth.service import EmailInUse, create_user
from app.db import SessionLocal
from app.models import Role


def main() -> None:
    parser = argparse.ArgumentParser(description="Управление HelpDesk")
    parser.add_argument("command", choices=["create-admin"])
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="Администратор")
    args = parser.parse_args()
    password = getpass("Пароль нового администратора: ")
    if password != getpass("Повторите пароль: "):
        parser.exit(1, "Пароли не совпадают.\n")
    try:
        data = RegisterRequest(name=args.name, email=args.email, password=password)
    except ValidationError as exc:
        for error in exc.errors(include_input=False, include_url=False):
            print(f"{error['loc'][0]} — {error['msg']}")
        parser.exit(1)
    with SessionLocal() as db:
        try:
            create_user(db, data, role=Role.ADMIN)
        except EmailInUse:
            parser.exit(1, "Этот email уже занят. Используйте отдельный адрес администратора.\n")
    print(f"Администратор {args.email} создан.")


if __name__ == "__main__":
    main()
