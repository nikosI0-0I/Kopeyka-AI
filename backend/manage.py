"""Run from the repository root: python -m backend.manage create-admin."""
import argparse
from getpass import getpass
from backend.database.connection import SessionLocal
from backend.schemas.auth import RegisterRequest
from backend.services.auth_service import AuthService


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["create-admin"])
    parser.parse_args()
    payload = RegisterRequest(email=input("Email: "), full_name=input("Full name: "),
                              password=getpass("Password (10+ characters): "))
    with SessionLocal() as db:
        user = AuthService.register(db, payload)
        user.role = "admin"
        db.commit()
        print("Administrator created.")


if __name__ == "__main__":
    main()
