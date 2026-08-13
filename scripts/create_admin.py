"""Create the first administrator without placing a password in shell history."""

import argparse
import getpass
import os

from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.auth import User


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    password = os.getenv("ADMIN_INITIAL_PASSWORD") or getpass.getpass("Initial password: ")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters")
    with SessionLocal() as database:
        email = args.email.strip().lower()
        if database.scalar(select(User.id).where(func.lower(User.email) == email)):
            raise SystemExit("An account with that email already exists")
        user = User(email=email, password_hash=hash_password(password), role="Admin")
        database.add(user)
        database.commit()
        print("Administrator created successfully")


if __name__ == "__main__":
    main()
