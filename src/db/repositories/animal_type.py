from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AnimalType, Pet


async def list_animal_types(session: AsyncSession) -> list[AnimalType]:
    result = await session.scalars(
        select(AnimalType).order_by(AnimalType.name)
    )
    return list(result)


async def get_animal_type(
    session: AsyncSession,
    animal_type_id: int,
) -> AnimalType | None:
    return await session.get(AnimalType, animal_type_id)


async def count_pets_for_animal_type(
    session: AsyncSession,
    animal_type_id: int,
) -> int:
    result = await session.scalar(
        select(func.count(Pet.id)).where(
            Pet.animal_type_id == animal_type_id
        )
    )
    return int(result or 0)


async def create_animal_type(
    session: AsyncSession,
    name: str,
) -> bool:
    existing = await session.scalar(
        select(AnimalType.id).where(AnimalType.name == name)
    )
    if existing is not None:
        return False

    session.add(AnimalType(name=name))
    await session.flush()
    return True


async def rename_animal_type(
    session: AsyncSession,
    animal_type_id: int,
    name: str,
) -> str:
    animal_type = await session.get(AnimalType, animal_type_id)
    if animal_type is None:
        return "not_found"

    if animal_type.name == name:
        return "ok"

    duplicate = await session.scalar(
        select(AnimalType.id).where(
            AnimalType.name == name,
            AnimalType.id != animal_type_id,
        )
    )
    if duplicate is not None:
        return "duplicate"

    animal_type.name = name
    await session.flush()
    return "ok"


async def delete_animal_type(
    session: AsyncSession,
    animal_type_id: int,
) -> str:
    animal_type = await session.get(AnimalType, animal_type_id)
    if animal_type is None:
        return "not_found"

    pet_count = await count_pets_for_animal_type(session, animal_type_id)
    if pet_count > 0:
        return "has_pets"

    await session.delete(animal_type)
    await session.flush()
    return "ok"
