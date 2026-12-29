from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .models import AnimalType, Application, Shelter, Pet


async def get_animal_types(session: AsyncSession) -> list[str]:
    result = await session.scalars(
        select(AnimalType.name)
        .join(AnimalType.pets)
        .where(Pet.is_available.is_(True))
        .distinct()
        .order_by(AnimalType.name)
    )
    return list(result)


async def get_cities(
    session: AsyncSession,
    animal_type: str,
) -> list[str]:
    result = await session.scalars(
        select(Shelter.city)
        .join(Shelter.pets)
        .join(Pet.animal_type)
        .where(
            AnimalType.name == animal_type,
            Pet.is_available.is_(True),
        )
        .distinct()
        .order_by(Shelter.city)
    )
    return list(result)


async def get_shelters(
    session: AsyncSession,
    city: str,
    animal_type: str,
) -> list[Shelter]:
    result = await session.scalars(
        select(Shelter)
        .join(Shelter.pets)
        .join(Pet.animal_type)
        .where(
            Shelter.city == city,
            AnimalType.name == animal_type,
            Pet.is_available.is_(True),
        )
        .distinct()
        .order_by(Shelter.id)
    )
    return list(result)


async def get_pets(
    session: AsyncSession,
    shelter_id: int,
    animal_type: str,
) -> list[Pet]:
    result = await session.scalars(
        select(Pet)
        .join(Pet.animal_type)
        .where(
            Pet.shelter_id == shelter_id,
            AnimalType.name == animal_type,
            Pet.is_available.is_(True),
        )
        .order_by(Pet.id)
    )
    return list(result)


async def get_pet(
    session: AsyncSession,
    pet_id: int,
) -> Pet | None:
    return await session.scalar(
        select(Pet)
        .options(
            selectinload(Pet.shelter),
            selectinload(Pet.animal_type),
        )
        .where(Pet.id == pet_id)
    )


async def get_applications(
    session: AsyncSession,
    limit: int = 20,
) -> list[Application]:
    result = await session.scalars(
        select(Application)
        .options(
            selectinload(Application.pet)
            .selectinload(Pet.shelter),
            selectinload(Application.pet)
            .selectinload(Pet.animal_type),
        )
        .order_by(Application.created_at.desc())
        .limit(limit)
    )
    return list(result)