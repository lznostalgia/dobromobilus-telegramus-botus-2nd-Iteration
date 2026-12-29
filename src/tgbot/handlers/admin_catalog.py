from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import ADMIN_IDS
from db.database import Database
from db.repositories.admin import is_extra_admin
from db.repositories.animal_type import list_animal_types
from db.repositories.application import (
    approve_application,
    count_pending_for_pet,
    get_application,
    list_decided_applications,
    list_pending_applications,
    pending_user_ids_for_pet,
    reject_application,
    set_application_comment,
)
from db.repositories.pet import (
    MAX_PET_PHOTOS,
    add_pet_photo,
    create_pet,
    delete_pet_photo,
    get_admin_pet,
    list_pet_photos,
    list_shelter_pets,
    move_pet,
    update_pet_description,
)
from db.repositories.shelter import (
    create_shelter,
    get_shelter,
    list_shelters,
    update_shelter_address,
)
from tgbot.keyboards.inline import (
    AdminApplicationCallback,
    AdminMoveCallback,
    AdminPetCallback,
    AdminPetTypeCallback,
    AdminShelterCallback,
    PetPhotoNavCallback,
    admin_application_keyboard,
    admin_applications_keyboard,
    admin_move_shelters_keyboard,
    admin_pet_groups_keyboard,
    admin_pet_keyboard,
    admin_pet_types_keyboard,
    admin_pets_keyboard,
    admin_shelter_keyboard,
    admin_shelters_keyboard,
    cancel_catalog_keyboard,
    confirm_application_decision_keyboard,
    confirm_move_pet_keyboard,
    LABEL_DONE,
    LABEL_SKIP,
    finish_pet_photos_keyboard,
)
from tgbot.media.pet_card import render_pet_card, sorted_photos
from tgbot.states.admin import AdminStates
from tgbot.text_screen import show_text


router = Router(name="admin_catalog")


def clipped(text: str | None, limit: int) -> str | None:
    if text is None:
        return None
    value = text.strip()
    if not value or len(value) > limit:
        return None
    return value


async def is_admin_user(db: Database, telegram_id: int) -> bool:
    if telegram_id in ADMIN_IDS:
        return True
    async with db.session_factory() as session:
        return await is_extra_admin(session, telegram_id)


async def notify(callback: CallbackQuery, notices: list[tuple[int, str]]) -> None:
    for user_id, text in notices:
        try:
            await callback.bot.send_message(user_id, text)
        except TelegramAPIError:
            continue


async def show_shelters(
    callback: CallbackQuery,
    db: Database,
    *,
    purpose: str,
    notice: str | None = None,
    answer: bool = True,
    home: bool = False,
):
    async with db.session_factory() as session:
        shelters = await list_shelters(session)

    title = "Приюты:" if purpose == "manage" else "Выберите приют:"
    if not shelters:
        title = "Приютов пока нет." if purpose == "manage" else "Сначала создайте приют."
    if notice:
        title = f"{notice}\n\n{title}"

    await show_text(
        callback,
        title,
        admin_shelters_keyboard(
            shelters,
            purpose=purpose,
            back_action="home" if home else "menu",
        ),
    )
    if answer:
        await callback.answer()


async def show_shelter_card(
    callback: CallbackQuery,
    db: Database,
    shelter_id: int,
    notice: str | None = None,
):
    async with db.session_factory() as session:
        shelter = await get_shelter(session, shelter_id)

    if shelter is None:
        await show_shelters(callback, db, purpose="manage", notice="Приют не найден.")
        return

    text = (
        f"Приют: {shelter.name}\n"
        f"Город: {shelter.city}\n"
        f"Адрес: {shelter.address}"
    )
    if notice:
        text = f"{notice}\n\n{text}"

    await show_text(callback, text, admin_shelter_keyboard(shelter.id))
    await callback.answer()


async def show_pets(
    callback: CallbackQuery,
    db: Database,
    shelter_id: int,
    notice: str | None = None,
):
    async with db.session_factory() as session:
        shelter = await get_shelter(session, shelter_id)

    if shelter is None:
        await show_shelters(callback, db, purpose="pets", notice="Приют не найден.")
        return

    text = f"Животные приюта «{shelter.name}»:"
    if notice:
        text = f"{notice}\n\n{text}"

    await show_text(callback, text, admin_pet_groups_keyboard(shelter.id))
    await callback.answer()


async def show_pet_group(
    callback: CallbackQuery,
    db: Database,
    shelter_id: int,
    *,
    issued: bool,
    notice: str | None = None,
):
    async with db.session_factory() as session:
        shelter = await get_shelter(session, shelter_id)
        pets = await list_shelter_pets(
            session,
            shelter_id,
            available=not issued,
        )

    if shelter is None:
        await show_shelters(callback, db, purpose="pets", notice="Приют не найден.")
        return

    title = "Выданные" if issued else "Не выданные"
    text = f"{title} животные приюта «{shelter.name}»:"
    if not pets:
        text = f"В приюте «{shelter.name}» нет таких животных."
    if notice:
        text = f"{notice}\n\n{text}"

    await show_text(callback, text, admin_pets_keyboard(pets, shelter.id))
    await callback.answer()


async def show_pet_card(
    callback: CallbackQuery,
    db: Database,
    pet_id: int,
    notice: str | None = None,
    *,
    photo_index: int = 0,
):
    async with db.session_factory() as session:
        pet = await get_admin_pet(session, pet_id)
        pending = await count_pending_for_pet(session, pet_id) if pet else 0

    if pet is None or pet.shelter is None or pet.animal_type is None:
        await show_shelters(callback, db, purpose="pets", notice="Питомец не найден.")
        return

    photos = sorted_photos(pet)
    if photos:
        photo_index = photo_index % len(photos)
    else:
        photo_index = 0

    await render_pet_card(
        callback,
        pet,
        admin_pet_keyboard(
            pet.id,
            pet.shelter.id,
            issued=not pet.is_available,
            photo_index=photo_index,
            photo_count=len(photos),
        ),
        index=photo_index,
        pending=pending,
        notice=notice,
    )
    await callback.answer()


async def show_pending_applications(
    callback: CallbackQuery,
    db: Database,
    notice: str | None = None,
    *,
    home: bool = False,
):
    async with db.session_factory() as session:
        applications = await list_pending_applications(session)

    text = "Ожидающие заявки:" if applications else "Ожидающих заявок нет."
    if notice:
        text = f"{notice}\n\n{text}"

    if callback.message:
        await callback.message.edit_text(
            text,
            reply_markup=admin_applications_keyboard(
                applications,
                back_action="home" if home else "menu",
            ),
        )
    await callback.answer()


def application_text(application) -> str:
    pet = application.pet
    username = (
        f"@{application.telegram_username}"
        if application.telegram_username
        else "не указан"
    )
    if pet is None:
        pet_line = "питомец не найден"
        shelter_line = "неизвестен"
    else:
        pet_line = f"{pet.name} ({pet.animal_type.name})"
        shelter_line = pet.shelter.name if pet.shelter else "неизвестен"
    created = (
        application.created_at.strftime("%d.%m.%Y %H:%M")
        if application.created_at
        else "неизвестно"
    )
    status_label = {
        "pending": "ожидает",
        "approved": "выдана",
        "rejected": "отклонена",
    }.get(application.status, application.status)
    lines = [
        f"Заявка #{application.id}",
        f"Статус: {status_label}",
        f"Питомец: {pet_line}",
        f"Пользователь ID: {application.telegram_user_id}",
        f"Username: {username}",
        f"Приют: {shelter_line}",
        f"Дата: {created}",
    ]
    if application.comment:
        lines.append(f"Комментарий: {application.comment}")
    return "\n".join(lines)


async def show_application_card(
    callback: CallbackQuery,
    db: Database,
    application_id: int,
    notice: str | None = None,
):
    async with db.session_factory() as session:
        application = await get_application(session, application_id)

    if application is None:
        await show_pending_applications(
            callback,
            db,
            notice="Заявка не найдена.",
        )
        return

    text = application_text(application)
    if notice:
        text = f"{notice}\n\n{text}"

    if callback.message:
        await callback.message.edit_text(
            text,
            reply_markup=admin_application_keyboard(
                application.id,
                pending=application.status == "pending",
                has_comment=bool(application.comment),
            ),
        )
    await callback.answer()


async def show_decided_applications(
    callback: CallbackQuery,
    db: Database,
    notice: str | None = None,
):
    async with db.session_factory() as session:
        applications = await list_decided_applications(session)

    text = "Обработанные заявки:" if applications else "Обработанных заявок нет."
    if notice:
        text = f"{notice}\n\n{text}"

    if callback.message:
        await callback.message.edit_text(
            text,
            reply_markup=admin_applications_keyboard(applications, decided=True),
        )
    await callback.answer()


async def begin_add_shelter(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.waiting_for_shelter_name)
    await state.update_data(shelter_name=None, shelter_city=None, shelter_id=None)
    if callback.message:
        await callback.message.edit_text(
            "Отправьте название приюта. Не длиннее 150 символов.",
            reply_markup=cancel_catalog_keyboard(),
        )
    await callback.answer()


async def begin_add_pet(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    shelter_id: int,
):
    async with db.session_factory() as session:
        shelter = await get_shelter(session, shelter_id)
        types = await list_animal_types(session)

    if shelter is None:
        await show_shelters(callback, db, purpose="pets", notice="Приют не найден.")
        return
    if not types:
        await callback.answer(
            "Сначала создайте тип животных.",
            show_alert=True,
        )
        return

    await state.set_state(AdminStates.waiting_for_pet_name)
    await state.update_data(shelter_id=shelter_id, pet_name=None)
    if callback.message:
        await callback.message.edit_text(
            f"Отправьте имя животного для приюта «{shelter.name}».\n"
            "Не длиннее 100 символов.",
            reply_markup=cancel_catalog_keyboard(),
        )
    await callback.answer()


@router.message(AdminStates.waiting_for_shelter_name)
async def process_shelter_name(message: Message, state: FSMContext, db: Database):
    if message.from_user is None:
        return
    if not await is_admin_user(db, message.from_user.id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return
    name = clipped(message.text, 150)
    if name is None:
        await message.answer("Название должно быть от 1 до 150 символов.")
        return
    await state.update_data(shelter_name=name)
    await state.set_state(AdminStates.waiting_for_shelter_city)
    await message.answer(
        "Отправьте город. Не длиннее 100 символов.",
        reply_markup=cancel_catalog_keyboard(),
    )


@router.message(AdminStates.waiting_for_shelter_city)
async def process_shelter_city(message: Message, state: FSMContext, db: Database):
    if message.from_user is None:
        return
    if not await is_admin_user(db, message.from_user.id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return
    city = clipped(message.text, 100)
    if city is None:
        await message.answer("Город должен быть от 1 до 100 символов.")
        return
    await state.update_data(shelter_city=city)
    await state.set_state(AdminStates.waiting_for_shelter_address)
    await message.answer(
        "Отправьте адрес. Не длиннее 255 символов.",
        reply_markup=cancel_catalog_keyboard(),
    )


@router.message(AdminStates.waiting_for_shelter_address)
async def process_shelter_address(message: Message, state: FSMContext, db: Database):
    if message.from_user is None:
        return
    if not await is_admin_user(db, message.from_user.id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return
    address = clipped(message.text, 255)
    if address is None:
        await message.answer("Адрес должен быть от 1 до 255 символов.")
        return
    data = await state.get_data()
    name = data.get("shelter_name")
    city = data.get("shelter_city")
    if not isinstance(name, str) or not isinstance(city, str):
        await state.clear()
        await message.answer("Начните добавление приюта заново.")
        return
    async with db.session_factory.begin() as session:
        await create_shelter(session, name, city, address)
    await state.clear()
    async with db.session_factory() as session:
        shelters = await list_shelters(session)
    await message.answer(
        f"Приют «{name}» добавлен.\n\nПриюты:",
        reply_markup=admin_shelters_keyboard(shelters, purpose="manage"),
    )


@router.message(AdminStates.waiting_for_shelter_new_address)
async def process_new_shelter_address(
    message: Message,
    state: FSMContext,
    db: Database,
):
    if message.from_user is None:
        return
    if not await is_admin_user(db, message.from_user.id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return
    address = clipped(message.text, 255)
    if address is None:
        await message.answer("Адрес должен быть от 1 до 255 символов.")
        return
    shelter_id = (await state.get_data()).get("shelter_id")
    if not isinstance(shelter_id, int):
        await state.clear()
        await message.answer("Не удалось определить приют.")
        return
    async with db.session_factory.begin() as session:
        updated = await update_shelter_address(session, shelter_id, address)
    await state.clear()
    if not updated:
        async with db.session_factory() as session:
            shelters = await list_shelters(session)
        await message.answer(
            "Приют не найден.",
            reply_markup=admin_shelters_keyboard(shelters, purpose="manage"),
        )
        return
    async with db.session_factory() as session:
        shelter = await get_shelter(session, shelter_id)
    if shelter is None:
        await message.answer("Приют не найден.")
        return
    await message.answer(
        f"Адрес обновлён.\n\nПриют: {shelter.name}\n"
        f"Город: {shelter.city}\nАдрес: {shelter.address}",
        reply_markup=admin_shelter_keyboard(shelter.id),
    )


@router.message(AdminStates.waiting_for_pet_name)
async def process_pet_name(message: Message, state: FSMContext, db: Database):
    if message.from_user is None:
        return
    if not await is_admin_user(db, message.from_user.id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return
    name = clipped(message.text, 100)
    if name is None:
        await message.answer("Имя должно быть от 1 до 100 символов.")
        return
    await state.update_data(pet_name=name)
    await state.set_state(AdminStates.waiting_for_pet_description)
    await message.answer(
        f"Отправьте описание для «{name}».\nНе длиннее 1000 символов.",
        reply_markup=cancel_catalog_keyboard(),
    )


@router.message(AdminStates.waiting_for_pet_description)
async def process_pet_description(message: Message, state: FSMContext, db: Database):
    if message.from_user is None:
        return
    if not await is_admin_user(db, message.from_user.id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return
    description = clipped(message.text, 1000)
    if description is None:
        await message.answer("Описание должно быть от 1 до 1000 символов.")
        return
    async with db.session_factory() as session:
        types = await list_animal_types(session)
    if not types:
        await state.clear()
        await message.answer("Сначала создайте тип животных.")
        return
    data = await state.get_data()
    name = data.get("pet_name")
    await state.update_data(pet_description=description)
    await state.set_state(AdminStates.waiting_for_pet_type)
    await message.answer(
        f"Выберите тип для «{name}»:",
        reply_markup=admin_pet_types_keyboard(types),
    )


@router.message(AdminStates.waiting_for_pet_type)
async def remind_pet_type(message: Message, db: Database):
    if message.from_user is None:
        return
    if not await is_admin_user(db, message.from_user.id):
        return
    await message.answer("Выберите тип кнопкой под предыдущим сообщением.")


@router.message(AdminStates.waiting_for_pet_description_edit)
async def process_pet_description_edit(
    message: Message,
    state: FSMContext,
    db: Database,
):
    if message.from_user is None:
        return
    if not await is_admin_user(db, message.from_user.id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return
    description = clipped(message.text, 1000)
    if description is None:
        await message.answer("Описание должно быть от 1 до 1000 символов.")
        return
    data = await state.get_data()
    pet_id = data.get("pet_id")
    if not isinstance(pet_id, int):
        await state.clear()
        await message.answer("Не удалось определить питомца.")
        return
    async with db.session_factory.begin() as session:
        pet = await update_pet_description(session, pet_id, description)
    await state.clear()
    if pet is None:
        await message.answer("Питомец не найден.")
        return
    await message.answer("Описание обновлено.")
    # Re-open card via a synthetic callback is awkward; send a short notice with open via next admin action.
    async with db.session_factory() as session:
        pet = await get_admin_pet(session, pet_id)
        pending = await count_pending_for_pet(session, pet_id) if pet else 0
    if pet is None or pet.shelter is None:
        return
    photos = sorted_photos(pet)
    await render_pet_card(
        message,
        pet,
        admin_pet_keyboard(
            pet.id,
            pet.shelter.id,
            issued=not pet.is_available,
            photo_count=len(photos),
        ),
        pending=pending,
        notice="Описание обновлено.",
    )


@router.message(AdminStates.waiting_for_pet_photos, F.photo)
async def process_pet_photo(message: Message, state: FSMContext, db: Database):
    if message.from_user is None or not message.photo:
        return
    if not await is_admin_user(db, message.from_user.id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return
    data = await state.get_data()
    pet_id = data.get("pet_id")
    if not isinstance(pet_id, int):
        await state.clear()
        await message.answer("Не удалось определить питомца.")
        return
    file_id = message.photo[-1].file_id
    async with db.session_factory.begin() as session:
        result, _photo = await add_pet_photo(
            session,
            pet_id,
            telegram_file_id=file_id,
        )
        photos = await list_pet_photos(session, pet_id)
    if result == "limit":
        await message.answer(
            f"Уже максимум {MAX_PET_PHOTOS} фото.",
            reply_markup=finish_pet_photos_keyboard(pet_id),
        )
        return
    if result != "ok":
        await message.answer("Не удалось сохранить фото.")
        return
    await message.answer(
        f"Фото добавлено ({len(photos)}/{MAX_PET_PHOTOS}). "
        f"Пришлите ещё или нажмите «{LABEL_DONE}».",
        reply_markup=finish_pet_photos_keyboard(pet_id),
    )


@router.message(AdminStates.waiting_for_pet_photos)
async def remind_pet_photos(message: Message, db: Database):
    if message.from_user is None:
        return
    if not await is_admin_user(db, message.from_user.id):
        return
    await message.answer(
        f"Пришлите фото питомца или нажмите «{LABEL_DONE}» / «{LABEL_SKIP}»."
    )


@router.message(AdminStates.waiting_for_application_comment)
async def process_application_comment(
    message: Message,
    state: FSMContext,
    db: Database,
):
    if message.from_user is None:
        return
    if not await is_admin_user(db, message.from_user.id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return

    comment = clipped(message.text, 500)
    if comment is None:
        await message.answer("Комментарий должен быть от 1 до 500 символов.")
        return

    data = await state.get_data()
    application_id = data.get("application_id")
    mode = data.get("comment_mode")
    if not isinstance(application_id, int) or mode not in {"approve", "reject", "edit"}:
        await state.clear()
        await message.answer("Не удалось определить заявку. Откройте её снова.")
        return

    async with db.session_factory() as session:
        application = await get_application(session, application_id)
    if application is None or application.pet is None:
        await state.clear()
        await message.answer("Заявка не найдена.")
        return
    if mode != "edit" and application.status != "pending":
        await state.clear()
        await message.answer("Заявка уже обработана.")
        return

    await state.update_data(pending_comment=comment)
    if mode == "approve":
        question = (
            f"Выдать «{application.pet.name}» пользователю "
            f"{application.telegram_user_id}?\nКомментарий: {comment}"
        )
        confirm_action = "confirm_approve"
    elif mode == "reject":
        question = (
            f"Вы уверены, что хотите отклонить заявку "
            f"на «{application.pet.name}»?\nКомментарий: {comment}"
        )
        confirm_action = "confirm_reject"
    else:
        question = (
            f"Вы уверены, что хотите сохранить комментарий "
            f"к заявке на «{application.pet.name}»?\n{comment}"
        )
        confirm_action = "confirm_comment"
    await message.answer(
        question,
        reply_markup=confirm_application_decision_keyboard(
            application_id,
            action=confirm_action,
        ),
    )


@router.callback_query(AdminPetTypeCallback.filter())
async def choose_pet_type(
    callback: CallbackQuery,
    callback_data: AdminPetTypeCallback,
    state: FSMContext,
    db: Database,
):
    if not await is_admin_user(db, callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    data = await state.get_data()
    name = data.get("pet_name")
    description = data.get("pet_description")
    shelter_id = data.get("shelter_id")
    if (
        not isinstance(name, str)
        or not isinstance(description, str)
        or not isinstance(shelter_id, int)
    ):
        await state.clear()
        await callback.answer("Начните добавление заново.", show_alert=True)
        return
    async with db.session_factory.begin() as session:
        pet = await create_pet(
            session,
            name,
            callback_data.animal_type_id,
            shelter_id,
            description,
        )
    if pet is None:
        await state.clear()
        await callback.answer("Приют или тип не найден.", show_alert=True)
        return
    await state.set_state(AdminStates.waiting_for_pet_photos)
    await state.update_data(pet_id=pet.id, shelter_id=shelter_id)
    if callback.message:
        await callback.message.edit_text(
            f"Питомец «{name}» создан.\n"
            f"Пришлите до {MAX_PET_PHOTOS} фото или нажмите «{LABEL_SKIP}».",
            reply_markup=finish_pet_photos_keyboard(pet.id),
        )
    await callback.answer()


@router.callback_query(AdminShelterCallback.filter())
async def shelter_action(
    callback: CallbackQuery,
    callback_data: AdminShelterCallback,
    state: FSMContext,
    db: Database,
):
    if not await is_admin_user(db, callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    shelter_id = callback_data.shelter_id
    action = callback_data.action

    if action == "open":
        await state.clear()
        await show_shelter_card(callback, db, shelter_id)
        return
    if action == "pets":
        await state.clear()
        await show_pets(callback, db, shelter_id)
        return
    if action == "available":
        await state.clear()
        await show_pet_group(callback, db, shelter_id, issued=False)
        return
    if action == "issued":
        await state.clear()
        await show_pet_group(callback, db, shelter_id, issued=True)
        return
    if action == "edit_address":
        await state.set_state(AdminStates.waiting_for_shelter_new_address)
        await state.update_data(shelter_id=shelter_id)
        if callback.message:
            await callback.message.edit_text(
                "Отправьте новый адрес. Не длиннее 255 символов.",
                reply_markup=cancel_catalog_keyboard(),
            )
        await callback.answer()
        return
    if action == "add_pet":
        await begin_add_pet(callback, state, db, shelter_id)
        return
    await callback.answer("Неизвестное действие.", show_alert=True)


@router.callback_query(AdminPetCallback.filter())
async def pet_action(
    callback: CallbackQuery,
    callback_data: AdminPetCallback,
    state: FSMContext,
    db: Database,
):
    if not await is_admin_user(db, callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    if callback_data.action == "open":
        await state.clear()
        await show_pet_card(callback, db, callback_data.pet_id)
        return
    if callback_data.action in {"photos_done", "photos_skip"}:
        await state.clear()
        notice = (
            "Фото сохранены."
            if callback_data.action == "photos_done"
            else "Питомец добавлен без фото."
        )
        await show_pet_card(callback, db, callback_data.pet_id, notice=notice)
        return
    if callback_data.action == "add_photo":
        await state.set_state(AdminStates.waiting_for_pet_photos)
        await state.update_data(pet_id=callback_data.pet_id)
        if callback.message:
            try:
                await callback.message.edit_text(
                    f"Пришлите фото (до {MAX_PET_PHOTOS}). Затем нажмите «{LABEL_DONE}».",
                    reply_markup=finish_pet_photos_keyboard(callback_data.pet_id),
                )
            except TelegramAPIError:
                await callback.message.answer(
                    f"Пришлите фото (до {MAX_PET_PHOTOS}). Затем нажмите «{LABEL_DONE}».",
                    reply_markup=finish_pet_photos_keyboard(callback_data.pet_id),
                )
        await callback.answer()
        return
    if callback_data.action == "delete_photo":
        async with db.session_factory.begin() as session:
            pet = await get_admin_pet(session, callback_data.pet_id)
            if pet is None:
                result = "not_found"
            else:
                photos = sorted_photos(pet)
                if not photos:
                    result = "not_found"
                else:
                    index = callback_data.index % len(photos)
                    result = await delete_pet_photo(session, photos[index].id)
        if result != "ok":
            await callback.answer("Фото не найдено.", show_alert=True)
            return
        await show_pet_card(
            callback,
            db,
            callback_data.pet_id,
            notice="Фото удалено.",
            photo_index=max(callback_data.index - 1, 0),
        )
        return
    if callback_data.action == "edit_description":
        async with db.session_factory() as session:
            pet = await get_admin_pet(session, callback_data.pet_id)
        if pet is None:
            await callback.answer("Питомец не найден.", show_alert=True)
            return
        await state.set_state(AdminStates.waiting_for_pet_description_edit)
        await state.update_data(pet_id=pet.id)
        prompt = (
            f"Отправьте новое описание для «{pet.name}».\n"
            "Не длиннее 1000 символов."
        )
        if callback.message:
            try:
                await callback.message.edit_text(
                    prompt,
                    reply_markup=cancel_catalog_keyboard(),
                )
            except TelegramAPIError:
                await callback.message.answer(
                    prompt,
                    reply_markup=cancel_catalog_keyboard(),
                )
        await callback.answer()
        return
    if callback_data.action == "move":
        async with db.session_factory() as session:
            pet = await get_admin_pet(session, callback_data.pet_id)
            shelters = await list_shelters(session)
        if pet is None:
            await show_shelters(callback, db, purpose="pets", notice="Питомец не найден.")
            return
        others = [shelter for shelter in shelters if shelter.id != pet.shelter_id]
        if not others:
            await callback.answer("Других приютов нет.", show_alert=True)
            return
        text = f"Куда переместить «{pet.name}»?"
        markup = admin_move_shelters_keyboard(pet.id, others)
        if callback.message:
            try:
                await callback.message.edit_text(text, reply_markup=markup)
            except TelegramAPIError:
                try:
                    await callback.message.delete()
                except TelegramAPIError:
                    pass
                await callback.message.answer(text, reply_markup=markup)
        await callback.answer()
        return
    await callback.answer("Неизвестное действие.", show_alert=True)


@router.callback_query(PetPhotoNavCallback.filter(F.scope == "admin"))
async def admin_pet_photo_nav(
    callback: CallbackQuery,
    callback_data: PetPhotoNavCallback,
    db: Database,
):
    if not await is_admin_user(db, callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await show_pet_card(
        callback,
        db,
        callback_data.pet_id,
        photo_index=callback_data.index,
    )


@router.callback_query(AdminMoveCallback.filter())
async def move_action(
    callback: CallbackQuery,
    callback_data: AdminMoveCallback,
    db: Database,
):
    if not await is_admin_user(db, callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return

    if callback_data.action == "pick":
        async with db.session_factory() as session:
            pet = await get_admin_pet(session, callback_data.pet_id)
            shelter = await get_shelter(session, callback_data.shelter_id)
        if pet is None or shelter is None:
            await callback.answer("Питомец или приют не найден.", show_alert=True)
            return
        if callback.message:
            await callback.message.edit_text(
                f"Вы уверены, что хотите переместить «{pet.name}» "
                f"в «{shelter.name}», {shelter.address}?",
                reply_markup=confirm_move_pet_keyboard(pet.id, shelter.id),
            )
        await callback.answer()
        return

    if callback_data.action == "confirm":
        async with db.session_factory.begin() as session:
            result = await move_pet(
                session,
                callback_data.pet_id,
                callback_data.shelter_id,
            )
            pet = await get_admin_pet(session, callback_data.pet_id)
            shelter = await get_shelter(session, callback_data.shelter_id)
            user_ids = await pending_user_ids_for_pet(session, callback_data.pet_id)
            pet_name = pet.name if pet else "питомец"
            if shelter is not None:
                move_text = (
                    f"Питомец «{pet_name}» переведён в приют «{shelter.name}». "
                    f"Адрес: {shelter.address}."
                )
            else:
                move_text = f"Питомец «{pet_name}» переведён в другой приют."
            notices = [(user_id, move_text) for user_id in user_ids]

        if result == "not_found":
            await show_shelters(callback, db, purpose="pets", notice="Питомец не найден.")
            return
        if result == "shelter_not_found":
            await show_pet_card(callback, db, callback_data.pet_id, notice="Приют не найден.")
            return
        if result == "same_shelter":
            await show_pet_card(
                callback,
                db,
                callback_data.pet_id,
                notice="Питомец уже находится в этом приюте.",
            )
            return
        await notify(callback, notices)
        await show_pet_card(callback, db, callback_data.pet_id, notice="Питомец перемещён.")
        return

    await callback.answer("Неизвестное действие.", show_alert=True)


@router.callback_query(AdminApplicationCallback.filter())
async def application_action(
    callback: CallbackQuery,
    callback_data: AdminApplicationCallback,
    state: FSMContext,
    db: Database,
):
    if not await is_admin_user(db, callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    application_id = callback_data.application_id
    action = callback_data.action

    if action == "open":
        await show_application_card(callback, db, application_id)
        return

    if action in {"approve", "reject", "comment"}:
        async with db.session_factory() as session:
            application = await get_application(session, application_id)
        if application is None or application.pet is None:
            await show_pending_applications(callback, db, notice="Заявка не найдена.")
            return
        if action != "comment" and application.status != "pending":
            await show_application_card(
                callback,
                db,
                application_id,
                notice="Заявка уже обработана.",
            )
            return
        mode = {"approve": "approve", "reject": "reject", "comment": "edit"}[action]
        prompt = {
            "approve": "Напишите комментарий к выдаче",
            "reject": "Напишите комментарий к отказу",
            "comment": "Напишите комментарий к заявке",
        }[action]
        await state.set_state(AdminStates.waiting_for_application_comment)
        await state.update_data(
            application_id=application_id,
            comment_mode=mode,
            pending_comment=None,
        )
        if callback.message:
            await callback.message.edit_text(
                f"{prompt} на «{application.pet.name}».\nНе длиннее 500 символов.",
                reply_markup=cancel_catalog_keyboard(),
            )
        await callback.answer()
        return

    if action == "confirm_approve":
        data = await state.get_data()
        comment = data.get("pending_comment")
        if not isinstance(comment, str) or data.get("application_id") != application_id:
            await callback.answer("Сначала напишите комментарий.", show_alert=True)
            return
        async with db.session_factory.begin() as session:
            result, notices = await approve_application(
                session,
                application_id,
                comment,
            )
        await state.clear()
        if result == "ok":
            await notify(callback, notices)
            await show_pending_applications(callback, db, notice="Питомец выдан.")
            return
        if result == "unavailable":
            await show_application_card(
                callback,
                db,
                application_id,
                notice="Повторно выдать уже недоступное животное нельзя.",
            )
            return
        await show_pending_applications(
            callback,
            db,
            notice="Заявка уже обработана или не найдена.",
        )
        return

    if action == "confirm_reject":
        data = await state.get_data()
        comment = data.get("pending_comment")
        if not isinstance(comment, str) or data.get("application_id") != application_id:
            await callback.answer("Сначала напишите комментарий.", show_alert=True)
            return
        async with db.session_factory.begin() as session:
            result, notices = await reject_application(
                session,
                application_id,
                comment,
            )
        await state.clear()
        if result == "ok":
            await notify(callback, notices)
            await show_pending_applications(callback, db, notice="Заявка отклонена.")
            return
        await show_pending_applications(
            callback,
            db,
            notice="Заявка уже обработана или не найдена.",
        )
        return

    if action == "confirm_comment":
        data = await state.get_data()
        comment = data.get("pending_comment")
        if not isinstance(comment, str) or data.get("application_id") != application_id:
            await callback.answer("Сначала напишите комментарий.", show_alert=True)
            return
        async with db.session_factory.begin() as session:
            result, notices = await set_application_comment(
                session,
                application_id,
                comment,
            )
        await state.clear()
        if result != "ok":
            await show_pending_applications(callback, db, notice="Заявка не найдена.")
            return
        await notify(callback, notices)
        await show_application_card(
            callback,
            db,
            application_id,
            notice="Комментарий сохранён.",
        )
        return

    await callback.answer("Неизвестное действие.", show_alert=True)


async def cancel_catalog(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
):
    data = await state.get_data()
    current = await state.get_state()
    shelter_id = data.get("shelter_id")
    await state.clear()

    if current == AdminStates.waiting_for_application_comment.state:
        application_id = data.get("application_id")
        if isinstance(application_id, int):
            await show_application_card(callback, db, application_id)
            return
    if current == AdminStates.waiting_for_shelter_new_address.state and isinstance(shelter_id, int):
        await show_shelter_card(callback, db, shelter_id)
        return
    if current in {
        AdminStates.waiting_for_pet_name.state,
        AdminStates.waiting_for_pet_description.state,
        AdminStates.waiting_for_pet_type.state,
    } and isinstance(shelter_id, int):
        await show_pets(callback, db, shelter_id, notice="Добавление отменено.")
        return
    if current in {
        AdminStates.waiting_for_pet_photos.state,
        AdminStates.waiting_for_pet_description_edit.state,
    }:
        pet_id = data.get("pet_id")
        if isinstance(pet_id, int):
            await show_pet_card(callback, db, pet_id, notice="Ввод отменён.")
            return
    await show_shelters(callback, db, purpose="manage", notice="Ввод отменён.")
