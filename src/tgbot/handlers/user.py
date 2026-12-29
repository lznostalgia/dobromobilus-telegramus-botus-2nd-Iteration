from aiogram import Router, F
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from db.database import Database
from db.repositories.shelter import (
    get_cities,
    get_shelters
)
from db.repositories.pet import (
    get_animal_types,
    get_pets,
    get_pet,
)
from db.repositories.application import create_application, list_user_applications

from tgbot.handlers.admin import is_admin_user
from tgbot.states.admin import AdminStates
from tgbot.states.user import UserStates
from tgbot.keyboards.inline import (
    main_menu_keyboard,
    animal_types_keyboard,
    cities_keyboard,
    shelters_keyboard,
    pets_keyboard,
    pet_details_keyboard,
    confirm_application_keyboard,
    BrowseCallback,
    UserMenuCallback,
    AnimalTypeCallback,
    CityCallback,
    ShelterCallback,
    PetCallback,
    PetActionCallback,
    PetPhotoNavCallback,
    BackCallback,
)
from tgbot.media.pet_card import render_pet_card, sorted_photos
from tgbot.text_screen import show_text


router = Router(name="user")

WELCOME_TEXT = (
    "Добро пожаловать в бот приюта!\n"
    "Поможем найти питомца."
)


async def replace_with_text(
    callback: CallbackQuery,
    text: str,
    reply_markup=None,
    *,
    parse_mode: str | None = None,
):
    await show_text(callback, text, reply_markup, parse_mode=parse_mode)


async def menu_markup(db: Database, user_id: int | None):
    is_admin = False
    if user_id is not None:
        is_admin = await is_admin_user(db, user_id)
    return main_menu_keyboard(is_admin=is_admin)


# ---------- DISPLAY HELPERS ----------

async def show_types(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
):
    async with db.session_factory() as session:
        animal_types = await get_animal_types(session)

    if not animal_types:
        await replace_with_text(callback, "Пока нет доступных животных.")
        await callback.answer()
        return

    await state.clear()
    await state.update_data(animal_types=animal_types)
    await state.set_state(UserStates.choosing_animal_type)

    await replace_with_text(
        callback,
        "Какого питомца вы ищете?",
        animal_types_keyboard(animal_types),
    )
    await callback.answer()


async def show_cities(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
):
    data = await state.get_data()
    animal_type = data.get("animal_type")

    if not animal_type:
        await callback.answer(
            "Начните выбор заново.",
            show_alert=True,
        )
        return

    async with db.session_factory() as session:
        cities = await get_cities(session, animal_type)

    if not cities:
        await replace_with_text(callback, "В этой категории пока нет доступных городов.")
        await callback.answer()
        return

    await state.update_data(cities=cities)
    await state.set_state(UserStates.choosing_city)

    await replace_with_text(
        callback,
        "Выберите город:",
        cities_keyboard(cities),
    )
    await callback.answer()


async def show_shelters(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
):
    data = await state.get_data()

    animal_type = data.get("animal_type")
    city = data.get("city")

    if not animal_type or not city:
        await callback.answer(
            "Начните выбор заново.",
            show_alert=True,
        )
        return

    async with db.session_factory() as session:
        shelters = await get_shelters(
            session,
            city,
            animal_type,
        )

    if not shelters:
        await replace_with_text(callback, "В этом городе нет подходящих приютов.")
        await callback.answer()
        return

    await state.set_state(UserStates.choosing_shelter)

    text = "Выберите приют:\n\n"

    for shelter in shelters:
        text += (
            f"**{shelter.name}**\n"
            f"Адрес: {shelter.address}\n\n"
        )

    await replace_with_text(
        callback,
        text,
        shelters_keyboard(shelters),
        parse_mode="Markdown",
    )
    await callback.answer()


async def show_pets(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
):
    data = await state.get_data()

    shelter_id = data.get("shelter_id")
    animal_type = data.get("animal_type")

    if shelter_id is None or not animal_type:
        await callback.answer(
            "Начните выбор заново.",
            show_alert=True,
        )
        return

    async with db.session_factory() as session:
        pets = await get_pets(
            session,
            shelter_id,
            animal_type,
        )

    if not pets:
        await replace_with_text(callback, "В этом приюте пока нет доступных питомцев.")
        await callback.answer()
        return

    await state.set_state(UserStates.choosing_pet)

    await replace_with_text(
        callback,
        "Выберите питомца:",
        pets_keyboard(pets),
    )
    await callback.answer()


async def show_pet(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    pet_id: int,
    *,
    photo_index: int = 0,
):
    async with db.session_factory() as session:
        pet = await get_pet(session, pet_id)

    if pet is None or not pet.is_available:
        await callback.answer(
            "Этот питомец больше недоступен.",
            show_alert=True,
        )
        return

    await state.update_data(selected_pet_id=pet.id)
    await state.set_state(UserStates.viewing_pet)

    photos = sorted_photos(pet)
    if photos:
        photo_index = photo_index % len(photos)
    else:
        photo_index = 0

    await render_pet_card(
        callback,
        pet,
        pet_details_keyboard(
            pet.id,
            photo_index=photo_index,
            photo_count=len(photos),
        ),
        index=photo_index,
    )
    await callback.answer()


STATUS_LABELS = {
    "pending": "ожидает",
    "approved": "одобрена",
    "rejected": "отклонена",
}


async def send_new_application(message: Message, state: FSMContext, db: Database):
    async with db.session_factory() as session:
        animal_types = await get_animal_types(session)

    if not animal_types:
        await message.answer("Пока нет доступных животных.")
        return

    await state.clear()
    await state.update_data(animal_types=animal_types)
    await state.set_state(UserStates.choosing_animal_type)
    await message.answer(
        "Какого питомца вы ищете?",
        reply_markup=animal_types_keyboard(animal_types),
    )


def user_status_text(applications) -> str:
    if not applications:
        return "У вас пока нет заявок."

    blocks = ["Ваши заявки:"]
    for application in applications:
        pet_name = application.pet.name if application.pet else "питомец"
        status = STATUS_LABELS.get(application.status, application.status)
        lines = [f"«{pet_name}» — {status}"]
        if application.comment:
            lines.append(f"Комментарий: {application.comment}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


async def send_user_status(message: Message, db: Database, user_id: int):
    async with db.session_factory() as session:
        applications = await list_user_applications(session, user_id)
    await message.answer(
        user_status_text(applications),
        reply_markup=await menu_markup(db, user_id),
    )

@router.message(CommandStart())
async def start(
    message: Message,
    state: FSMContext,
    db: Database,
):
    await state.clear()
    user_id = message.from_user.id if message.from_user else None

    await message.answer(
        WELCOME_TEXT,
        reply_markup=await menu_markup(db, user_id),
    )


@router.message(F.text, ~F.text.startswith("/"), ~StateFilter(AdminStates))
async def plain_text_menu(
    message: Message,
    state: FSMContext,
    db: Database,
):
    await state.clear()
    user_id = message.from_user.id if message.from_user else None

    await message.answer(
        WELCOME_TEXT,
        reply_markup=await menu_markup(db, user_id),
    )


@router.message(Command("apply"))
async def apply_command(message: Message, state: FSMContext, db: Database):
    await send_new_application(message, state, db)


@router.message(Command("status"))
async def status_command(message: Message, db: Database):
    if message.from_user is None:
        return
    await send_user_status(message, db, message.from_user.id)


@router.callback_query(UserMenuCallback.filter())
async def user_menu(
    callback: CallbackQuery,
    callback_data: UserMenuCallback,
    db: Database,
):
    if callback_data.action != "status":
        await callback.answer("Неизвестное действие.", show_alert=True)
        return
    async with db.session_factory() as session:
        applications = await list_user_applications(session, callback.from_user.id)
    await replace_with_text(
        callback,
        user_status_text(applications),
        await menu_markup(db, callback.from_user.id),
    )
    await callback.answer()


@router.callback_query(BrowseCallback.filter())
async def browse(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
):
    await show_types(callback, state, db)


# ---------- CATEGORY ----------

@router.callback_query(AnimalTypeCallback.filter())
async def choose_animal_type(
    callback: CallbackQuery,
    callback_data: AnimalTypeCallback,
    state: FSMContext,
    db: Database,
):
    data = await state.get_data()
    animal_types = data.get("animal_types", [])

    index = callback_data.index

    if not 0 <= index < len(animal_types):
        await callback.answer(
            "Список устарел. Начните сначала.",
            show_alert=True,
        )
        return

    await state.update_data(
        animal_type=animal_types[index]
    )

    await show_cities(callback, state, db)


# ---------- CITY ----------

@router.callback_query(CityCallback.filter())
async def choose_city(
    callback: CallbackQuery,
    callback_data: CityCallback,
    state: FSMContext,
    db: Database,
):
    data = await state.get_data()
    cities = data.get("cities", [])

    index = callback_data.index

    if not 0 <= index < len(cities):
        await callback.answer(
            "Список устарел. Начните сначала.",
            show_alert=True,
        )
        return

    await state.update_data(city=cities[index])

    await show_shelters(callback, state, db)


# ---------- SHELTER ----------

@router.callback_query(ShelterCallback.filter())
async def choose_shelter(
    callback: CallbackQuery,
    callback_data: ShelterCallback,
    state: FSMContext,
    db: Database,
):
    data = await state.get_data()

    city = data.get("city")
    animal_type = data.get("animal_type")

    async with db.session_factory() as session:
        shelters = await get_shelters(
            session,
            city,
            animal_type,
        )

    if not any(
        shelter.id == callback_data.shelter_id
        for shelter in shelters
    ):
        await callback.answer(
            "Этот приют больше недоступен в выбранном списке.",
            show_alert=True,
        )
        return

    await state.update_data(
        shelter_id=callback_data.shelter_id
    )

    await show_pets(callback, state, db)


# ---------- PET ----------

@router.callback_query(PetCallback.filter())
async def choose_pet(
    callback: CallbackQuery,
    callback_data: PetCallback,
    state: FSMContext,
    db: Database,
):
    data = await state.get_data()

    shelter_id = data.get("shelter_id")
    animal_type = data.get("animal_type")

    async with db.session_factory() as session:
        pets = await get_pets(
            session,
            shelter_id,
            animal_type,
        )

    if not any(
        pet.id == callback_data.pet_id
        for pet in pets
    ):
        await callback.answer(
            "Этот питомец больше недоступен.",
            show_alert=True,
        )
        return

    await show_pet(
        callback,
        state,
        db,
        callback_data.pet_id,
    )


@router.callback_query(PetPhotoNavCallback.filter(F.scope == "user"))
async def user_pet_photo_nav(
    callback: CallbackQuery,
    callback_data: PetPhotoNavCallback,
    state: FSMContext,
    db: Database,
):
    await show_pet(
        callback,
        state,
        db,
        callback_data.pet_id,
        photo_index=callback_data.index,
    )


# ---------- APPLICATION ----------

@router.callback_query(PetActionCallback.filter())
async def pet_action(
    callback: CallbackQuery,
    callback_data: PetActionCallback,
    state: FSMContext,
    db: Database,
):
    if callback_data.action == "apply":
        await state.update_data(
            selected_pet_id=callback_data.pet_id
        )
        await state.set_state(
            UserStates.confirming_application
        )

        await replace_with_text(
            callback,
            "Подтвердите, что хотите оставить заявку "
            "на выбранного питомца.",
            confirm_application_keyboard(callback_data.pet_id),
        )
        await callback.answer()
        return

    if callback_data.action == "confirm":
        pet_id = callback_data.pet_id

        # Проверяем, что пользователь действительно выбрал этого питомца.
        data = await state.get_data()

        if data.get("selected_pet_id") != pet_id:
            await callback.answer(
                "Выбор устарел. Начните сначала.",
                show_alert=True,
            )
            return

        user = callback.from_user

        async with db.session_factory.begin() as session:
            result = await create_application(
                session=session,
                telegram_user_id=user.id,
                telegram_username=user.username,
                pet_id=pet_id,
            )

        if result == "created":
            text = "Заявка успешно отправлена!"
        elif result == "duplicate":
            text = "У вас уже есть заявка на этого питомца."
        else:
            text = "К сожалению, питомец больше недоступен."

        await state.clear()
        await replace_with_text(
            callback,
            text,
            await menu_markup(db, user.id),
        )
        await callback.answer()
        return


# ---------- BACK NAVIGATION ----------

@router.callback_query(BackCallback.filter())
async def go_back(
    callback: CallbackQuery,
    callback_data: BackCallback,
    state: FSMContext,
    db: Database,
):
    target = callback_data.target

    if target == "types":
        await show_types(callback, state, db)

    elif target == "cities":
        await show_cities(callback, state, db)

    elif target == "shelters":
        await show_shelters(callback, state, db)

    elif target == "pets":
        await show_pets(callback, state, db)

    elif target == "pet":
        data = await state.get_data()
        pet_id = data.get("selected_pet_id")

        if pet_id is None:
            await callback.answer(
                "Начните выбор заново.",
                show_alert=True,
            )
            return

        await show_pet(callback, state, db, pet_id)

    else:
        await callback.answer(
            "Неизвестное действие.",
            show_alert=True,
        )