from pathlib import Path

from aiogram.exceptions import TelegramAPIError
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Message,
)

from db.models import Pet, PetPhoto

CAPTION_LIMIT = 1024
PROJECT_ROOT = Path(__file__).resolve().parents[3]


def sorted_photos(pet: Pet) -> list[PetPhoto]:
    return sorted(pet.photos, key=lambda photo: (photo.position, photo.id))


def photo_media(photo: PetPhoto) -> str | FSInputFile:
    if photo.telegram_file_id:
        return photo.telegram_file_id
    if not photo.local_path:
        raise ValueError("photo has no source")
    path = PROJECT_ROOT / photo.local_path
    if not path.is_file():
        raise FileNotFoundError(photo.local_path)
    return FSInputFile(path)


def build_pet_caption(
    pet: Pet,
    *,
    index: int = 0,
    photo_count: int = 0,
    pending: int | None = None,
    notice: str | None = None,
) -> str:
    type_name = pet.animal_type.name if pet.animal_type else "—"
    shelter_name = pet.shelter.name if pet.shelter else "—"
    city = pet.shelter.city if pet.shelter else "—"
    address = pet.shelter.address if pet.shelter else "—"
    description = (pet.description or "").strip() or "Описание пока не указано."

    lines = [
        f"Питомец: {pet.name}",
        f"Категория: {type_name}",
        "",
        description,
        "",
        f"Приют: {shelter_name}",
        f"Город: {city}",
        f"Адрес: {address}",
    ]
    if pending is not None:
        status = "доступен" if pet.is_available else "выдан"
        lines.extend(
            [
                f"Статус: {status}",
                f"Ожидающих заявок: {pending}",
            ]
        )
    if photo_count > 0:
        lines.append(f"Фото {index + 1}/{photo_count}")
    text = "\n".join(lines)
    if notice:
        text = f"{notice}\n\n{text}"
    if len(text) > CAPTION_LIMIT:
        text = text[: CAPTION_LIMIT - 1] + "…"
    return text


async def render_pet_card(
    target: CallbackQuery | Message,
    pet: Pet,
    keyboard: InlineKeyboardMarkup,
    *,
    index: int = 0,
    pending: int | None = None,
    notice: str | None = None,
    replace_message: Message | None = None,
) -> Message | None:
    photos = sorted_photos(pet)
    if photos:
        index = index % len(photos)
    else:
        index = 0

    caption = build_pet_caption(
        pet,
        index=index,
        photo_count=len(photos),
        pending=pending,
        notice=notice,
    )

    message = replace_message
    if message is None and isinstance(target, CallbackQuery):
        message = target.message
    chat_id = None
    bot = None
    if isinstance(target, CallbackQuery):
        bot = target.bot
        chat_id = target.message.chat.id if target.message else None
    else:
        bot = target.bot
        chat_id = target.chat.id

    if not photos:
        if message is not None:
            if message.photo:
                try:
                    await message.delete()
                except TelegramAPIError:
                    pass
                if bot is not None and chat_id is not None:
                    return await bot.send_message(
                        chat_id,
                        caption,
                        reply_markup=keyboard,
                    )
            else:
                try:
                    return await message.edit_text(caption, reply_markup=keyboard)
                except TelegramAPIError:
                    if bot is not None and chat_id is not None:
                        return await bot.send_message(
                            chat_id,
                            caption,
                            reply_markup=keyboard,
                        )
        if bot is not None and chat_id is not None:
            return await bot.send_message(chat_id, caption, reply_markup=keyboard)
        return None

    media_source = photo_media(photos[index])
    if message is not None and message.photo:
        try:
            return await message.edit_media(
                media=InputMediaPhoto(media=media_source, caption=caption),
                reply_markup=keyboard,
            )
        except TelegramAPIError:
            try:
                await message.delete()
            except TelegramAPIError:
                pass
    elif message is not None and not message.photo:
        try:
            await message.delete()
        except TelegramAPIError:
            pass

    if bot is None or chat_id is None:
        return None
    return await bot.send_photo(
        chat_id,
        photo=media_source,
        caption=caption,
        reply_markup=keyboard,
    )
