from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy.exc import IntegrityError

from db.database import Database
from db.repositories.admin import (
    is_extra_admin,
    get_extra_admins,
    add_extra_admin,
    remove_extra_admin,
)
from db.repositories.animal_type import (
    list_animal_types,
    get_animal_type,
    count_pets_for_animal_type,
    create_animal_type,
    rename_animal_type,
    delete_animal_type,
)
from tgbot.handlers.admin_catalog import (
    begin_add_shelter,
    cancel_catalog,
    show_decided_applications,
    show_pending_applications,
    show_shelters,
)

from db.repositories.application import list_pending_applications
from db.repositories.shelter import list_shelters
from config import ADMIN_IDS
from tgbot.commands import clear_admin_commands, publish_admin_commands
from tgbot.states.admin import AdminStates
from tgbot.keyboards.inline import (
    admin_menu_keyboard,
    admin_ids_keyboard,
    admin_applications_keyboard,
    admin_shelters_keyboard,
    cancel_add_admin_keyboard,
    admin_animal_types_keyboard,
    admin_animal_type_keyboard,
    confirm_rename_animal_type_keyboard,
    cancel_animal_type_input_keyboard,
    AdminActionCallback,
    RemoveAdminCallback,
    AdminAnimalTypeCallback,
)


router = Router(name="admin")

ANIMAL_TYPE_NAME_LIMIT = 30


# ---------- AUTHORIZATION ----------

async def is_admin_user(
    db: Database,
    telegram_id: int,
) -> bool:
    # Основные администраторы из .env
    if telegram_id in ADMIN_IDS:
        return True

    # Дополнительные администраторы из БД
    async with db.session_factory() as session:
        return await is_extra_admin(session, telegram_id)


def is_root_admin(telegram_id: int) -> bool:
    return telegram_id in ADMIN_IDS


async def reject_access(message: Message):
    await message.answer("У вас нет доступа к админ-панели.")


# ---------- ADMIN MENU ----------

@router.message(Command("admin"))
async def admin_start(
    message: Message,
    db: Database,
):
    if message.from_user is None:
        return

    if not await is_admin_user(db, message.from_user.id):
        await reject_access(message)
        return

    await message.answer(
        "Панель администратора:",
        reply_markup=admin_menu_keyboard(
            is_root=is_root_admin(message.from_user.id)
        ),
    )


async def reject_admin_command(message: Message, db: Database) -> bool:
    if message.from_user is None:
        return True
    if await is_admin_user(db, message.from_user.id):
        return False
    await message.answer("У вас нет доступа к админ-панели.")
    return True


@router.message(Command("requests"))
async def admin_requests(message: Message, state: FSMContext, db: Database):
    if await reject_admin_command(message, db):
        return
    await state.clear()
    async with db.session_factory() as session:
        applications = await list_pending_applications(session)
    text = "Ожидающие заявки:" if applications else "Ожидающих заявок нет."
    await message.answer(
        text,
        reply_markup=admin_applications_keyboard(applications),
    )


@router.message(Command("shelters"))
async def admin_shelters(message: Message, state: FSMContext, db: Database):
    if await reject_admin_command(message, db):
        return
    await state.clear()
    async with db.session_factory() as session:
        shelters = await list_shelters(session)
    text = "Приюты:" if shelters else "Приютов пока нет."
    await message.answer(
        text,
        reply_markup=admin_shelters_keyboard(shelters, purpose="manage"),
    )


@router.message(Command("pets"))
async def admin_pets(message: Message, state: FSMContext, db: Database):
    if await reject_admin_command(message, db):
        return
    await state.clear()
    async with db.session_factory() as session:
        shelters = await list_shelters(session)
    text = "Выберите приют:" if shelters else "Сначала создайте приют."
    await message.answer(
        text,
        reply_markup=admin_shelters_keyboard(shelters, purpose="pets"),
    )


# ---------- APPLICATIONS ----------

async def show_applications(
    callback: CallbackQuery,
    db: Database,
    *,
    home: bool = False,
):
    await show_pending_applications(callback, db, home=home)


# ---------- ADDITIONAL ADMINS LIST ----------

async def show_admins(
    callback: CallbackQuery,
    db: Database,
):
    async with db.session_factory() as session:
        admins = await get_extra_admins(session)

    if admins:
        text = "Дополнительные администраторы:"
    else:
        text = "Дополнительных администраторов пока нет."

    if callback.message:
        await callback.message.edit_text(
            text,
            reply_markup=admin_ids_keyboard(admins),
        )

    await callback.answer()


# ---------- CALLBACK HANDLER ----------

@router.callback_query(AdminActionCallback.filter())
async def admin_action(
    callback: CallbackQuery,
    callback_data: AdminActionCallback,
    state: FSMContext,
    db: Database,
):
    user_id = callback.from_user.id

    # Проверяем права при каждом административном действии.
    if not await is_admin_user(db, user_id):
        await callback.answer(
            "Доступ запрещён.",
            show_alert=True,
        )
        return

    action = callback_data.action
    data = await state.get_data()
    home = bool(callback_data.home) or data.get("home_back") is True

    if action == "home":
        await state.clear()
        from tgbot.handlers.user import WELCOME_TEXT, menu_markup
        from tgbot.text_screen import show_text

        await show_text(
            callback,
            WELCOME_TEXT,
            await menu_markup(db, user_id),
        )
        await callback.answer()
        return

    if action == "applications":
        await state.update_data(home_back=home)
        await show_applications(callback, db, home=home)
        return

    if action == "decided_applications":
        await state.clear()
        if home:
            await state.update_data(home_back=True)
        await show_decided_applications(callback, db)
        return

    if action == "menu":
        await state.clear()

        if callback.message:
            await callback.message.edit_text(
                "Панель администратора:",
                reply_markup=admin_menu_keyboard(
                    is_root=is_root_admin(user_id)
                ),
            )

        await callback.answer()
        return

    # Управлять дополнительными администраторами
    # может только основной администратор из .env.
    if action in {"admins", "add_admin", "cancel_add"}:
        if not is_root_admin(user_id):
            await callback.answer(
                "У вас нет прав управлять администраторами.",
                show_alert=True,
            )
            return

    if action == "admins":
        await show_admins(callback, db)
        return

    if action == "add_admin":
        await state.set_state(
            AdminStates.waiting_for_admin_id
        )

        if callback.message:
            await callback.message.edit_text(
                "Отправьте Telegram ID нового администратора.\n"
                "Например: 123456789",
                reply_markup=cancel_add_admin_keyboard(),
            )

        await callback.answer()
        return

    if action == "cancel_add":
        await state.clear()

        if callback.message:
            await callback.message.edit_text(
                "Добавление отменено.",
                reply_markup=admin_menu_keyboard(
                    is_root=True
                ),
            )

        await callback.answer()
        return

    if action == "animal_types":
        await state.clear()
        await show_animal_types(callback, db)
        return

    if action == "add_animal_type":
        await state.set_state(AdminStates.waiting_for_animal_type_name)
        await state.update_data(animal_type_id=None, pending_name=None)

        if callback.message:
            await callback.message.edit_text(
                "Отправьте название нового типа животных.\n"
                "Не длиннее 30 символов.",
                reply_markup=cancel_animal_type_input_keyboard(),
            )

        await callback.answer()
        return

    if action == "cancel_animal_type":
        data = await state.get_data()
        animal_type_id = data.get("animal_type_id")
        await state.clear()

        if animal_type_id:
            await show_animal_type_card(callback, db, animal_type_id)
            return

        await show_animal_types(callback, db, notice="Ввод отменён.")
        return

    if action == "shelters":
        await state.clear()
        if home:
            await state.update_data(home_back=True)
        await show_shelters(callback, db, purpose="manage", home=home)
        return

    if action == "pets":
        await state.clear()
        if home:
            await state.update_data(home_back=True)
        await show_shelters(callback, db, purpose="pets", home=home)
        return

    if action == "add_shelter":
        await begin_add_shelter(callback, state)
        return

    if action == "cancel_catalog":
        await cancel_catalog(callback, state, db)
        return

    await callback.answer(
        "Неизвестное действие.",
        show_alert=True,
    )


# ---------- ADD ADMIN BY MESSAGE ----------

@router.message(AdminStates.waiting_for_admin_id)
async def process_new_admin(
    message: Message,
    state: FSMContext,
    db: Database,
):
    if message.from_user is None:
        return

    user_id = message.from_user.id

    # Повторно проверяем права даже при вводе обычного сообщения.
    if not is_root_admin(user_id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return

    if not message.text:
        await message.answer(
            "Отправьте числовой Telegram ID."
        )
        return

    try:
        new_admin_id = int(message.text.strip())
    except ValueError:
        await message.answer(
            "ID должен состоять из цифр. Попробуйте ещё раз."
        )
        return

    if new_admin_id <= 0:
        await message.answer("Некорректный Telegram ID.")
        return

    if new_admin_id in ADMIN_IDS:
        await message.answer(
            "Этот пользователь уже является основным администратором."
        )
        return

    try:
        async with db.session_factory.begin() as session:
            added = await add_extra_admin(
                session,
                new_admin_id,
            )
    except IntegrityError:
        # Например, если две операции добавили один ID одновременно.
        added = False

    if added:
        await publish_admin_commands(message.bot, new_admin_id)
        result_text = (
            f"Дополнительный администратор {new_admin_id} добавлен."
        )
    else:
        result_text = (
            f"ID {new_admin_id} уже зарегистрирован как администратор."
        )

    await state.clear()

    async with db.session_factory() as session:
        admins = await get_extra_admins(session)

    await message.answer(
        result_text + "\n\nДополнительные администраторы:",
        reply_markup=admin_ids_keyboard(admins),
    )


# ---------- REMOVE ADMIN ----------

@router.callback_query(RemoveAdminCallback.filter())
async def delete_admin(
    callback: CallbackQuery,
    callback_data: RemoveAdminCallback,
    db: Database,
):
    user_id = callback.from_user.id

    # Только основные администраторы могут удалять ID.
    if not is_root_admin(user_id):
        await callback.answer(
            "Недостаточно прав.",
            show_alert=True,
        )
        return

    telegram_id = callback_data.telegram_id

    # Защита основных администраторов.
    if telegram_id in ADMIN_IDS:
        await callback.answer(
            "Нельзя удалить основного администратора.",
            show_alert=True,
        )
        return

    async with db.session_factory.begin() as session:
        removed = await remove_extra_admin(
            session,
            telegram_id,
        )

    if removed:
        await clear_admin_commands(callback.bot, telegram_id)

    async with db.session_factory() as session:
        admins = await get_extra_admins(session)

    text = (
        f"Администратор {telegram_id} удалён."
        if removed
        else "Администратор не найден."
    )

    if callback.message:
        await callback.message.edit_text(
            text + "\n\nДополнительные администраторы:",
            reply_markup=admin_ids_keyboard(admins),
        )

    await callback.answer()


# ---------- ANIMAL TYPES ----------

def parse_animal_type_name(text: str | None) -> str | None:
    if not text:
        return None

    name = text.strip()
    if not name or len(name) > ANIMAL_TYPE_NAME_LIMIT:
        return None

    return name


async def show_animal_types(
    callback: CallbackQuery,
    db: Database,
    notice: str | None = None,
    *,
    answer: bool = True,
):
    async with db.session_factory() as session:
        animal_types = await list_animal_types(session)

    if animal_types:
        text = "Типы животных:"
    else:
        text = "Типов животных пока нет."

    if notice:
        text = f"{notice}\n\n{text}"

    if callback.message:
        await callback.message.edit_text(
            text,
            reply_markup=admin_animal_types_keyboard(animal_types),
        )

    if answer:
        await callback.answer()


async def show_animal_type_card(
    callback: CallbackQuery,
    db: Database,
    animal_type_id: int,
    notice: str | None = None,
    *,
    answer: bool = True,
):
    async with db.session_factory() as session:
        animal_type = await get_animal_type(session, animal_type_id)
        pet_count = await count_pets_for_animal_type(session, animal_type_id)

    if animal_type is None:
        await show_animal_types(
            callback,
            db,
            notice="Тип не найден.",
            answer=answer,
        )
        return

    text = (
        f"Тип: {animal_type.name}\n"
        f"Животных: {pet_count}"
    )
    if notice:
        text = f"{notice}\n\n{text}"

    if callback.message:
        await callback.message.edit_text(
            text,
            reply_markup=admin_animal_type_keyboard(
                animal_type.id,
                can_delete=pet_count == 0,
            ),
        )

    if answer:
        await callback.answer()


async def animal_types_list_message(
    message: Message,
    db: Database,
    notice: str,
):
    async with db.session_factory() as session:
        animal_types = await list_animal_types(session)

    if animal_types:
        text = f"{notice}\n\nТипы животных:"
    else:
        text = f"{notice}\n\nТипов животных пока нет."

    await message.answer(
        text,
        reply_markup=admin_animal_types_keyboard(animal_types),
    )


@router.message(AdminStates.waiting_for_animal_type_name)
async def process_new_animal_type(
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

    name = parse_animal_type_name(message.text)
    if name is None:
        await message.answer(
            "Название должно быть от 1 до 30 символов. Попробуйте ещё раз."
        )
        return

    try:
        async with db.session_factory.begin() as session:
            created = await create_animal_type(session, name)
    except IntegrityError:
        created = False

    await state.clear()

    if created:
        notice = f"Тип «{name}» добавлен."
    else:
        notice = f"Тип «{name}» уже существует."

    await animal_types_list_message(message, db, notice)


@router.message(AdminStates.waiting_for_animal_type_rename)
async def process_animal_type_rename(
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

    data = await state.get_data()
    animal_type_id = data.get("animal_type_id")
    if not isinstance(animal_type_id, int):
        await state.clear()
        await message.answer("Не удалось определить тип. Откройте его снова.")
        return

    name = parse_animal_type_name(message.text)
    if name is None:
        await message.answer(
            "Название должно быть от 1 до 30 символов. Попробуйте ещё раз."
        )
        return

    async with db.session_factory() as session:
        animal_type = await get_animal_type(session, animal_type_id)

    if animal_type is None:
        await state.clear()
        await animal_types_list_message(message, db, "Тип не найден.")
        return

    await state.update_data(pending_name=name)
    await message.answer(
        f"Вы уверены, что хотите переименовать «{animal_type.name}» в «{name}»?",
        reply_markup=confirm_rename_animal_type_keyboard(animal_type_id),
    )


@router.callback_query(AdminAnimalTypeCallback.filter())
async def animal_type_action(
    callback: CallbackQuery,
    callback_data: AdminAnimalTypeCallback,
    state: FSMContext,
    db: Database,
):
    if not await is_admin_user(db, callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return

    animal_type_id = callback_data.animal_type_id
    action = callback_data.action

    if action == "open":
        await state.clear()
        await show_animal_type_card(callback, db, animal_type_id)
        return

    if action == "rename":
        async with db.session_factory() as session:
            animal_type = await get_animal_type(session, animal_type_id)

        if animal_type is None:
            await show_animal_types(callback, db, notice="Тип не найден.")
            return

        await state.set_state(AdminStates.waiting_for_animal_type_rename)
        await state.update_data(
            animal_type_id=animal_type_id,
            pending_name=None,
        )

        if callback.message:
            await callback.message.edit_text(
                f"Отправьте новое название для «{animal_type.name}».\n"
                "Не длиннее 30 символов.",
                reply_markup=cancel_animal_type_input_keyboard(),
            )

        await callback.answer()
        return

    if action == "delete":
        async with db.session_factory.begin() as session:
            result = await delete_animal_type(session, animal_type_id)

        if result == "has_pets":
            await callback.answer(
                "Нельзя удалить: есть связанные животные",
                show_alert=True,
            )
            await show_animal_type_card(
                callback,
                db,
                animal_type_id,
                answer=False,
            )
            return

        if result == "not_found":
            await show_animal_types(callback, db, notice="Тип не найден.")
            return

        await state.clear()
        await show_animal_types(callback, db, notice="Тип удалён.")
        return

    if action == "cancel_rename":
        await state.clear()
        await show_animal_type_card(callback, db, animal_type_id)
        return

    if action == "confirm_rename":
        data = await state.get_data()
        new_name = data.get("pending_name")
        stored_id = data.get("animal_type_id")

        if not isinstance(new_name, str) or stored_id != animal_type_id:
            await callback.answer(
                "Сначала отправьте новое название.",
                show_alert=True,
            )
            return

        try:
            async with db.session_factory.begin() as session:
                result = await rename_animal_type(
                    session,
                    animal_type_id,
                    new_name,
                )
        except IntegrityError:
            result = "duplicate"

        await state.clear()

        if result == "duplicate":
            await show_animal_type_card(
                callback,
                db,
                animal_type_id,
                notice=f"Тип «{new_name}» уже существует.",
            )
            return

        if result == "not_found":
            await show_animal_types(callback, db, notice="Тип не найден.")
            return

        await show_animal_types(
            callback,
            db,
            notice=f"Тип переименован в «{new_name}».",
        )
        return

    await callback.answer("Неизвестное действие.", show_alert=True)