from sqlalchemy import func, select

from db.models import AnimalType, Application, Pet, Shelter
from db.repositories.application import (
    create_application,
    reject_application,
)


async def add_available_pet(session) -> Pet:
    animal_type = AnimalType(name="Кошка")
    shelter = Shelter(name="Дом", city="Казань", address="ул. Лесная, 12")
    session.add_all([animal_type, shelter])
    await session.flush()

    pet = Pet(
        name="Мурка",
        animal_type_id=animal_type.id,
        shelter_id=shelter.id,
        is_available=True,
    )
    session.add(pet)
    await session.flush()
    return pet


async def test_second_pending_application_is_duplicate(session):
    pet = await add_available_pet(session)

    first = await create_application(session, 100, "user", pet.id)
    second = await create_application(session, 100, "user", pet.id)

    assert first == "created"
    assert second == "duplicate"


async def test_rejected_application_can_be_sent_again(session):
    pet = await add_available_pet(session)

    assert await create_application(session, 100, "user", pet.id) == "created"
    result, _notices = await reject_application(session, 1, "Нет документов")
    assert result == "ok"

    again = await create_application(session, 100, "user", pet.id)
    await session.commit()

    statuses = list(await session.scalars(
        select(Application.status).order_by(Application.id)
    ))
    total = await session.scalar(select(func.count(Application.id)))

    assert again == "created"
    assert statuses == ["rejected", "pending"]
    assert total == 2


async def test_approved_application_does_not_block_a_new_one(session):
    pet = await add_available_pet(session)
    session.add(
        Application(
            telegram_user_id=100,
            telegram_username="user",
            pet_id=pet.id,
            status="approved",
            comment="Уже выдавали",
        )
    )
    await session.flush()

    result = await create_application(session, 100, "user", pet.id)

    assert result == "created"
