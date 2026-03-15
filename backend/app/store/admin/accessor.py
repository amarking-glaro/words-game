from hashlib import sha256
from typing import TYPE_CHECKING

from sqlalchemy import select

from app.base.base_accessor import BaseAccessor
from app.store.database.models import AdminModel

if TYPE_CHECKING:
    from app.web.app import Application


class AdminAccessor(BaseAccessor):
    async def connect(self, app: "Application") -> None:
        await super().connect(app)
        if await self.get_by_email(email=app.config.admin.email) is None:
            await self.create_admin(
                email=app.config.admin.email, password=app.config.admin.password
            )

    async def get_by_email(self, email: str) -> AdminModel | None:
        async with self.app.database.session() as session:
            stmt = select(AdminModel).where(AdminModel.email == email)
            result = await session.execute(stmt)
            return result.scalars().first()

    async def create_admin(self, email: str, password: str) -> AdminModel:
        async with self.app.database.session() as session:
            try:
                admin = AdminModel(
                    email=email, password=sha256(password.encode()).hexdigest()
                )
                session.add(admin)
                await session.commit()
                await session.refresh(admin)
            except Exception as e:
                await session.rollback()
                self.logger.warning(
                    "Error while creating admin on startup: %s", e
                )
                raise
            else:
                return admin
