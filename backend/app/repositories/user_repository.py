import uuid
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    return (await db.execute(select(User).where(func.lower(User.email) == email.lower()))).scalars().first()


async def get_by_phone(db: AsyncSession, phone: str) -> User | None:
    return (await db.execute(select(User).where(User.phone_number == phone))).scalars().first()


async def get_by_id(db: AsyncSession, user_id: uuid.UUID | str) -> User | None:
    return (await db.execute(select(User).where(User.id == user_id))).scalars().first()


async def get_many(db: AsyncSession, ids: set) -> dict:
    if not ids:
        return {}
    rows = (await db.execute(select(User).where(User.id.in_(ids)))).scalars().all()
    return {u.id: u for u in rows}


async def create(db: AsyncSession, user_data: dict) -> User:
    db_user = User(**user_data)
    db.add(db_user)
    await db.flush()
    await db.refresh(db_user)
    return db_user


async def get_users_list(
    db: AsyncSession,
    role: Optional[str] = None,
    status: Optional[str] = None,
    county: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[User], int]:
    stmt = select(User)
    if role:
        stmt = stmt.where(User.role == role.upper())
    if status:
        stmt = stmt.where(User.is_active == (status.upper() == "ACTIVE"))
    if county:
        stmt = stmt.where(func.lower(User.county) == county.lower())
    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            User.full_name.ilike(like) | User.business_name.ilike(like)
            | User.phone_number.ilike(like) | User.email.ilike(like)
        )

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    stmt = stmt.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    return list((await db.execute(stmt)).scalars().all()), total


async def update_status(db: AsyncSession, user_id: uuid.UUID | str, status: str) -> User | None:
    user = await get_by_id(db, user_id)
    if not user:
        return None
    user.is_active = status.upper() == "ACTIVE"
    await db.flush()
    await db.refresh(user)
    return user
