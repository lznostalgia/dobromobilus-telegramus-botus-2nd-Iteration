from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import AnimalType, Shelter, Pet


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


async def list_shelters(session: AsyncSession) -> list[Shelter]:
    result = await session.scalars(
        select(Shelter).order_by(Shelter.city, Shelter.name, Shelter.id)
    )
    return list(result)


async def get_shelter(
    session: AsyncSession,
    shelter_id: int,
) -> Shelter | None:
    return await session.get(Shelter, shelter_id)


async def create_shelter(
    session: AsyncSession,
    name: str,
    city: str,
    address: str,
) -> Shelter:
    shelter = Shelter(name=name, city=city, address=address)
    session.add(shelter)
    await session.flush()
    return shelter


async def update_shelter_address(
    session: AsyncSession,
    shelter_id: int,
    address: str,
) -> bool:
    shelter = await session.get(Shelter, shelter_id)
    if shelter is None:
        return False
    shelter.address = address
    await session.flush()
    return True