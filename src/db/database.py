from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from .base import Base
from . import models



class Database:
    def __init__(self, url: str, *, echo: bool = False) -> None:
        self.engine = create_async_engine(
            url,
            echo=echo,
            pool_pre_ping=True,
        )
        self.session_factory = async_sessionmaker(
            self.engine,
            expire_on_commit=False,
        )

    async def create_tables(self) -> None:
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            await connection.execute(text(
                "ALTER TABLE applications "
                "ADD COLUMN IF NOT EXISTS status VARCHAR(20) "
                "NOT NULL DEFAULT 'pending'"
            ))
            await connection.execute(text(
                "ALTER TABLE applications "
                "ADD COLUMN IF NOT EXISTS decided_at TIMESTAMPTZ"
            ))
            await connection.execute(text(
                "ALTER TABLE applications "
                "ADD COLUMN IF NOT EXISTS comment VARCHAR(500)"
            ))
            await connection.execute(text(
                "ALTER TABLE pets "
                "ADD COLUMN IF NOT EXISTS description TEXT"
            ))
            await connection.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_applications_status "
                "ON applications (status)"
            ))
            await connection.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_pet_photos_pet_id "
                "ON pet_photos (pet_id)"
            ))

    async def close(self) -> None:
        await self.engine.dispose()
