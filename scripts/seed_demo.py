import asyncio
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import func, select

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

load_dotenv(ROOT / ".env")

from db.database import Database
from db.models import AnimalType, Application, Pet, PetPhoto, Shelter


SHELTERS = [
    ("Дом на Лесной", "Казань", "ул. Лесная, 12"),
    ("Приют У реки", "Москва", "наб. Речная, 4"),
    ("Тёплый двор", "Санкт-Петербург", "пр. Добрый, 8"),
]

DOGS = [
    "Рекс", "Барон", "Джек", "Граф", "Тузик",
    "Бобик", "Шарик", "Дружок", "Мухтар", "Полкан",
]
CATS = [
    "Мурка", "Василиса", "Снежок", "Барсик", "Кузя",
    "Маркиз", "Симона", "Персик", "Луна", "Ирис",
]

DOG_DESCRIPTIONS = [
    "Спокойный пёс, гуляет на поводке и ладит с детьми.",
    "Игривый компаньон, любит мячик и долгие прогулки.",
    "Ласковый и внимательный, уже знает базовые команды.",
    "Крупный друг семьи, охраняет дом без агрессии.",
    "Весёлый коротышка, быстро привыкает к новым людям.",
    "Тихий пёс для квартиры, любит лежать рядом.",
    "Активный спортсмен, подойдёт хозяйскому ритму.",
    "Дружелюбный и общительный, готов к переезду.",
    "Умный ученик, хорошо отзывается на кликер.",
    "Верный напарник для долгих маршрутов.",
]

CAT_DESCRIPTIONS = [
    "Ласковая кошка, мурлычет и спит на коленях.",
    "Любопытная и смелая, исследует все уголки дома.",
    "Светлый пушистик, спокойно живёт с другими кошками.",
    "Игривый охотник за перышком, ест сухой корм.",
    "Нежный домосед, предпочитает тихие вечера.",
    "Аристократ с мягким характером и чистыми привычками.",
    "Общительная кошка, встречает у двери.",
    "Рыжий оптимист, любит солнышко на подоконнике.",
    "Независимая, но вечером всегда рядом.",
    "Тихая красотка, идеальна для спокойной квартиры.",
]

# Превью Wikimedia Commons. Каждый файл скачивается один раз и переиспользуется.
DOG_PHOTO_URLS = [
    "https://upload.wikimedia.org/wikipedia/commons/2/26/YellowLabradorLooking_new.jpg",
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/8/87/Cute_Goldendoodle_Puppy.jpg/960px-Cute_Goldendoodle_Puppy.jpg",
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/0/04/Labrador_Retriever_%281210559%29.jpg/960px-Labrador_Retriever_%281210559%29.jpg",
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/6/63/Lemon_Dalmatian.JPG/960px-Lemon_Dalmatian.JPG",
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/b/bd/Black_and_White_Jack_Russell_Terrier.jpg/960px-Black_and_White_Jack_Russell_Terrier.jpg",
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/c/c2/Dog_walking_sideview_grass.JPG/960px-Dog_walking_sideview_grass.JPG",
]

CAT_PHOTO_URLS = [
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/b/ba/Cat_full_length.jpg/960px-Cat_full_length.jpg",
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/e/ed/Lurking_cat.jpg/960px-Lurking_cat.jpg",
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/2/2f/Black_cat_staring_at_the_camera_%282023-07-16%29.jpg/960px-Black_cat_staring_at_the_camera_%282023-07-16%29.jpg",
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/3/37/Cat_%28asleeping%29.jpg/960px-Cat_%28asleeping%29.jpg",
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/e/e1/Black-white_european_short_hair_cat.jpg/960px-Black-white_european_short_hair_cat.jpg",
    "https://thumb.wikimedia.org/wikipedia/commons/thumb/c/c7/Tabby_cat_with_blue_eyes-3336579.jpg/960px-Tabby_cat_with_blue_eyes-3336579.jpg",
]

MEDIA_DIR = ROOT / "media" / "pets"


def pet_plan():
    pets = []
    for index, name in enumerate(DOGS + CATS):
        kind = "Собака" if index < len(DOGS) else "Кошка"
        home = index % len(SHELTERS)
        if index < 8:
            state = "available"
            shelter = home
        elif index < 14:
            state = "issued"
            shelter = home
        else:
            state = "moved"
            shelter = (home + 1) % len(SHELTERS)
        if kind == "Собака":
            description = DOG_DESCRIPTIONS[index]
        else:
            description = CAT_DESCRIPTIONS[index - len(DOGS)]
        pets.append((name, kind, shelter, state, description, index))
    return pets


def ensure_photo(kind: str, slot: int, url: str) -> str:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{kind}_{slot:02d}.jpg"
    path = MEDIA_DIR / filename
    relative = f"media/pets/{filename}"
    if path.is_file() and path.stat().st_size > 0:
        return relative

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "dobromobilus-telegramus-botus-seed/1.0 (local demo)"},
    )
    last_error = None
    for attempt in range(6):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                path.write_bytes(response.read())
            time.sleep(1)
            return relative
        except urllib.error.HTTPError as error:
            last_error = error
            if error.code != 429:
                raise
            delay = int(error.headers.get("Retry-After", "5")) + attempt
            time.sleep(delay)
    raise last_error


def photo_paths_for(kind: str, index: int) -> list[str]:
    urls = DOG_PHOTO_URLS if kind == "Собака" else CAT_PHOTO_URLS
    prefix = "dog" if kind == "Собака" else "cat"
    return [
        ensure_photo(prefix, (index + shift) % len(urls), urls[(index + shift) % len(urls)])
        for shift in (0, 2, 4)
    ]


async def get_or_create_type(session, name: str) -> AnimalType:
    existing = await session.scalar(
        select(AnimalType).where(AnimalType.name == name)
    )
    if existing is not None:
        return existing
    animal_type = AnimalType(name=name)
    session.add(animal_type)
    await session.flush()
    return animal_type


async def get_or_create_shelter(session, name: str, city: str, address: str) -> Shelter:
    existing = await session.scalar(
        select(Shelter).where(Shelter.name == name)
    )
    if existing is not None:
        return existing
    shelter = Shelter(name=name, city=city, address=address)
    session.add(shelter)
    await session.flush()
    return shelter


async def ensure_photos(session, pet: Pet, kind: str, index: int) -> int:
    count = await session.scalar(
        select(func.count(PetPhoto.id)).where(PetPhoto.pet_id == pet.id)
    )
    if int(count or 0) > 0:
        return 0
    added = 0
    for position, local_path in enumerate(photo_paths_for(kind, index)):
        session.add(
            PetPhoto(
                pet_id=pet.id,
                position=position,
                local_path=local_path,
            )
        )
        added += 1
    await session.flush()
    return added


async def seed() -> None:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL is missing from the environment")

    database = Database(url)
    await database.create_tables()

    created_pets = 0
    skipped_pets = 0
    photos_added = 0

    async with database.session_factory.begin() as session:
        types = {
            "Собака": await get_or_create_type(session, "Собака"),
            "Кошка": await get_or_create_type(session, "Кошка"),
        }
        shelters = [
            await get_or_create_shelter(session, name, city, address)
            for name, city, address in SHELTERS
        ]

        pending_slots = {"available": 0, "moved": 0}
        issued_number = 0

        for name, kind, shelter_index, state, description, index in pet_plan():
            existing = await session.scalar(
                select(Pet).where(Pet.name == name)
            )
            if existing is not None:
                skipped_pets += 1
                if not existing.description:
                    existing.description = description
                photos_added += await ensure_photos(session, existing, kind, index)
                continue

            pet = Pet(
                name=name,
                description=description,
                animal_type_id=types[kind].id,
                shelter_id=shelters[shelter_index].id,
                is_available=state != "issued",
            )
            session.add(pet)
            await session.flush()
            created_pets += 1
            photos_added += await ensure_photos(session, pet, kind, index)

            if state == "issued":
                issued_number += 1
                session.add(
                    Application(
                        telegram_user_id=910000000 + issued_number,
                        telegram_username=f"demo_owner_{issued_number}",
                        pet_id=pet.id,
                        status="approved",
                        comment="Демо: питомец выдан.",
                        decided_at=datetime.now(timezone.utc),
                    )
                )
                continue

            if pending_slots[state] < 2:
                pending_slots[state] += 1
                number = 100 + pending_slots["available"] + pending_slots["moved"]
                session.add(
                    Application(
                        telegram_user_id=920000000 + number,
                        telegram_username=f"demo_user_{number}",
                        pet_id=pet.id,
                        status="pending",
                    )
                )

    await database.close()
    print(
        "Demo data ready. "
        f"Created pets: {created_pets}. "
        f"Skipped existing: {skipped_pets}. "
        f"Photos added: {photos_added}."
    )


if __name__ == "__main__":
    asyncio.run(seed())
