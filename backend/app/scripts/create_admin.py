"""
Create (or promote) an ADMIN account.

    uv run python -m app.scripts.create_admin --phone +254700000001 --name "Jane Admin" --password '...'
"""
import argparse
import asyncio

from sqlalchemy import select

from app.core.security import get_password_hash
from app.db.base import AsyncSessionLocal
from app.models.user import User, UserRole
from app.schemas.user import normalize_phone


async def main(phone: str, name: str, password: str, email: str | None):
    phone = normalize_phone(phone)
    async with AsyncSessionLocal() as db:
        user = (await db.execute(select(User).where(User.phone_number == phone))).scalars().first()
        if user:
            user.role = UserRole.ADMIN
            user.password_hash = get_password_hash(password)
            print(f"Promoted existing user {phone} to ADMIN")
        else:
            db.add(User(phone_number=phone, full_name=name, email=email, role=UserRole.ADMIN,
                        password_hash=get_password_hash(password), is_active=True, is_verified=True))
            print(f"Created ADMIN {phone}")
        await db.commit()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--phone", required=True)
    p.add_argument("--name", default="Admin")
    p.add_argument("--password", required=True)
    p.add_argument("--email")
    a = p.parse_args()
    if len(a.password) < 8:
        raise SystemExit("Password must be at least 8 characters")
    asyncio.run(main(a.phone, a.name, a.password, a.email))
