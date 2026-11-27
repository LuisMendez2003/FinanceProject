import getpass

from app.db import SessionLocal
from app.models import User
from app.security import hash_password


def main() -> None:
    email = input("Email: ").strip().lower()
    password = getpass.getpass("New password (min 10 chars): ")
    with SessionLocal() as db:
        user = db.get(User, 1)
        user.email = email
        user.password_hash = hash_password(password)
        db.commit()
    print("Done")


if __name__ == "__main__":
    main()