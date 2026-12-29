from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import Application, Pet


def application_detail_options():
    return (
        selectinload(Application.pet).selectinload(Pet.shelter),
        selectinload(Application.pet).selectinload(Pet.animal_type),
    )

async def get_applications(
    session: AsyncSession,
    limit: int = 10,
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


async def create_application(
    session: AsyncSession,
    telegram_user_id: int,
    telegram_username: str | None,
    pet_id: int,
) -> str:
    pet = await session.scalar(
        select(Pet).where(
            Pet.id == pet_id,
            Pet.is_available.is_(True),
        )
    )

    if pet is None:
        return "unavailable"

    existing = await session.scalar(
        select(Application.id).where(
            Application.telegram_user_id == telegram_user_id,
            Application.pet_id == pet_id,
            Application.status == "pending",
        )
    )

    if existing is not None:
        return "duplicate"

    session.add(
        Application(
            telegram_user_id=telegram_user_id,
            telegram_username=telegram_username,
            pet_id=pet_id,
            status="pending",
        )
    )

    await session.flush()
    return "created"


async def list_user_applications(
    session: AsyncSession,
    telegram_user_id: int,
    limit: int = 10,
) -> list[Application]:
    result = await session.scalars(
        select(Application)
        .options(*application_detail_options())
        .where(Application.telegram_user_id == telegram_user_id)
        .order_by(Application.created_at.desc())
        .limit(limit)
    )
    return list(result)


async def list_pending_applications(
    session: AsyncSession,
) -> list[Application]:
    result = await session.scalars(
        select(Application)
        .options(*application_detail_options())
        .where(Application.status == "pending")
        .order_by(Application.created_at.desc())
    )
    return list(result)


async def get_application(
    session: AsyncSession,
    application_id: int,
) -> Application | None:
    return await session.scalar(
        select(Application)
        .options(*application_detail_options())
        .where(Application.id == application_id)
    )


async def count_pending_for_pet(
    session: AsyncSession,
    pet_id: int,
) -> int:
    result = await session.scalar(
        select(func.count(Application.id)).where(
            Application.pet_id == pet_id,
            Application.status == "pending",
        )
    )
    return int(result or 0)


async def pending_user_ids_for_pet(
    session: AsyncSession,
    pet_id: int,
) -> list[int]:
    result = await session.scalars(
        select(Application.telegram_user_id).where(
            Application.pet_id == pet_id,
            Application.status == "pending",
        )
    )
    return list(result)


async def approve_application(
    session: AsyncSession,
    application_id: int,
    comment: str,
) -> tuple[str, list[tuple[int, str]]]:
    application = await session.scalar(
        select(Application)
        .options(selectinload(Application.pet).selectinload(Pet.shelter))
        .where(Application.id == application_id)
    )
    if application is None or application.pet is None:
        return "not_found", []
    if application.status != "pending":
        return "not_pending", []
    if not application.pet.is_available:
        return "unavailable", []

    now = datetime.now(timezone.utc)
    pet = application.pet
    shelter = pet.shelter
    shelter_text = (
        f"{shelter.name}, {shelter.city}, {shelter.address}"
        if shelter is not None
        else "приют не указан"
    )
    application.status = "approved"
    application.decided_at = now
    pet.is_available = False

    others = list(await session.scalars(
        select(Application).where(
            Application.pet_id == pet.id,
            Application.status == "pending",
            Application.id != application.id,
        )
    ))
    application.comment = comment
    notices = [
        (
            application.telegram_user_id,
            f"Ваша заявка одобрена. Питомец «{pet.name}» закреплён за вами. "
            f"Приют: {shelter_text}. Комментарий: {comment}",
        )
    ]
    for other in others:
        other.status = "rejected"
        other.decided_at = now
        other.comment = "Питомца уже выдали."
        notices.append(
            (
                other.telegram_user_id,
                f"Заявка на «{pet.name}» отклонена. Комментарий: Питомца уже выдали.",
            )
        )

    await session.flush()
    return "ok", notices


async def reject_application(
    session: AsyncSession,
    application_id: int,
    reason: str,
) -> tuple[str, list[tuple[int, str]]]:
    application = await session.scalar(
        select(Application)
        .options(selectinload(Application.pet))
        .where(Application.id == application_id)
    )
    if application is None or application.pet is None:
        return "not_found", []
    if application.status != "pending":
        return "not_pending", []

    application.status = "rejected"
    application.comment = reason
    application.decided_at = datetime.now(timezone.utc)
    await session.flush()
    return "ok", [
        (
            application.telegram_user_id,
            f"Заявка на «{application.pet.name}» отклонена. Комментарий: {reason}",
        )
    ]


async def list_decided_applications(
    session: AsyncSession,
) -> list[Application]:
    result = await session.scalars(
        select(Application)
        .options(*application_detail_options())
        .where(Application.status.in_(("approved", "rejected")))
        .order_by(Application.decided_at.desc())
        .limit(20)
    )
    return list(result)


async def set_application_comment(
    session: AsyncSession,
    application_id: int,
    comment: str,
) -> tuple[str, list[tuple[int, str]]]:
    application = await session.scalar(
        select(Application)
        .options(selectinload(Application.pet))
        .where(Application.id == application_id)
    )
    if application is None or application.pet is None:
        return "not_found", []

    application.comment = comment
    await session.flush()
    if application.status == "pending":
        return "ok", []
    return "ok", [
        (
            application.telegram_user_id,
            f"Комментарий к заявке на «{application.pet.name}» изменён: {comment}",
        )
    ]