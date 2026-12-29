from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import AnimalType, Pet, PetPhoto, Shelter

MAX_PET_PHOTOS = 10
PROJECT_ROOT = Path(__file__).resolve().parents[3]


def pet_detail_options():
    return (
        selectinload(Pet.shelter),
        selectinload(Pet.animal_type),
        selectinload(Pet.photos),
    )


async def get_animal_types(session: AsyncSession) -> list[str]:
    result = await session.scalars(
        select(AnimalType.name)
        .join(AnimalType.pets)
        .where(Pet.is_available.is_(True))
        .distinct()
        .order_by(AnimalType.name)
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
        .options(*pet_detail_options())
        .where(Pet.id == pet_id)
    )


async def list_shelter_pets(
    session: AsyncSession,
    shelter_id: int,
    *,
    available: bool,
) -> list[Pet]:
    result = await session.scalars(
        select(Pet)
        .options(selectinload(Pet.animal_type))
        .where(
            Pet.shelter_id == shelter_id,
            Pet.is_available.is_(available),
        )
        .order_by(Pet.name, Pet.id)
    )
    return list(result)


async def get_admin_pet(
    session: AsyncSession,
    pet_id: int,
) -> Pet | None:
    return await get_pet(session, pet_id)


async def create_pet(
    session: AsyncSession,
    name: str,
    animal_type_id: int,
    shelter_id: int,
    description: str,
) -> Pet | None:
    animal_type = await session.get(AnimalType, animal_type_id)
    shelter = await session.get(Shelter, shelter_id)
    if animal_type is None or shelter is None:
        return None

    pet = Pet(
        name=name,
        description=description,
        animal_type_id=animal_type_id,
        shelter_id=shelter_id,
        is_available=True,
    )
    session.add(pet)
    await session.flush()
    return pet


async def update_pet_description(
    session: AsyncSession,
    pet_id: int,
    description: str,
) -> Pet | None:
    pet = await get_pet(session, pet_id)
    if pet is None:
        return None
    pet.description = description
    await session.flush()
    return pet


async def list_pet_photos(
    session: AsyncSession,
    pet_id: int,
) -> list[PetPhoto]:
    result = await session.scalars(
        select(PetPhoto)
        .where(PetPhoto.pet_id == pet_id)
        .order_by(PetPhoto.position, PetPhoto.id)
    )
    return list(result)


async def add_pet_photo(
    session: AsyncSession,
    pet_id: int,
    *,
    local_path: str | None = None,
    telegram_file_id: str | None = None,
) -> tuple[str, PetPhoto | None]:
    if bool(local_path) == bool(telegram_file_id):
        return "invalid_source", None

    pet = await session.get(Pet, pet_id)
    if pet is None:
        return "not_found", None

    count = await session.scalar(
        select(func.count(PetPhoto.id)).where(PetPhoto.pet_id == pet_id)
    )
    if int(count or 0) >= MAX_PET_PHOTOS:
        return "limit", None

    next_position = await session.scalar(
        select(func.coalesce(func.max(PetPhoto.position), -1)).where(
            PetPhoto.pet_id == pet_id
        )
    )
    photo = PetPhoto(
        pet_id=pet_id,
        position=int(next_position or -1) + 1,
        local_path=local_path,
        telegram_file_id=telegram_file_id,
    )
    session.add(photo)
    await session.flush()
    return "ok", photo


async def delete_pet_photo(
    session: AsyncSession,
    photo_id: int,
) -> str:
    photo = await session.get(PetPhoto, photo_id)
    if photo is None:
        return "not_found"

    pet_id = photo.pet_id
    local_path = photo.local_path
    await session.delete(photo)
    await session.flush()

    remaining = await list_pet_photos(session, pet_id)
    for index, item in enumerate(remaining):
        item.position = index
    await session.flush()

    if local_path and local_path.startswith("media/uploads/"):
        path = PROJECT_ROOT / local_path
        if path.is_file():
            path.unlink(missing_ok=True)
    return "ok"


async def move_pet(
    session: AsyncSession,
    pet_id: int,
    shelter_id: int,
) -> str:
    pet = await session.get(Pet, pet_id)
    if pet is None:
        return "not_found"
    if pet.shelter_id == shelter_id:
        return "same_shelter"
    shelter = await session.get(Shelter, shelter_id)
    if shelter is None:
        return "shelter_not_found"
    pet.shelter_id = shelter_id
    await session.flush()
    return "ok"
