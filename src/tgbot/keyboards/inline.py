from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder

from db.models import AnimalType, Shelter, Pet, Admin


_BLANK = "\u2800"
# Одна кнопка в ряд на всю ширину. Хвост из пробелов Брайля сдвигает
# центрированную подпись, и иконка оказывается у левого края.
_FULL_WIDTH = 44
# Кнопка в ряду из двух: тот же приём, но короче, чтобы текст не обрезался.
_HALF_WIDTH = 18


def _units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _pad_left(text: str, width: int) -> str:
    pad = min(max(width - _units(text), 0), 64 - _units(text))
    if pad > 0:
        return text + _BLANK * pad
    return text


def icon_label(icon: str, text: str, *, width: int = _FULL_WIDTH) -> str:
    label = f"{icon} {text}"
    overflow = _units(label) - 64
    if overflow > 0:
        label = label[: len(label) - overflow - 1] + "…"
    return _pad_left(label, width)


def type_icon(name: str) -> str:
    lowered = name.casefold()
    if "кош" in lowered or "кот" in lowered or "cat" in lowered:
        return "🐱"
    if "соб" in lowered or "пёс" in lowered or "пес" in lowered or "dog" in lowered:
        return "🐶"
    return "🐾"


BTN_BACK = icon_label("◀️", "Назад")
BTN_BACK_LIST = icon_label("◀️", "Назад к списку")
BTN_CANCEL = icon_label("✖️", "Отмена")
LABEL_DONE = "✔️ Готово"
LABEL_SKIP = "⏭ Пропустить"
BTN_DONE = _pad_left(LABEL_DONE, _FULL_WIDTH)
BTN_SKIP = _pad_left(LABEL_SKIP, _FULL_WIDTH)


# ---------- CALLBACK DATA ----------

class BrowseCallback(CallbackData, prefix="browse"):
    action: str


class UserMenuCallback(CallbackData, prefix="umenu"):
    action: str


class AnimalTypeCallback(CallbackData, prefix="atype"):
    index: int


class CityCallback(CallbackData, prefix="city"):
    index: int


class ShelterCallback(CallbackData, prefix="shelter"):
    shelter_id: int


class PetCallback(CallbackData, prefix="pet"):
    pet_id: int


class PetActionCallback(CallbackData, prefix="petact"):
    action: str
    pet_id: int


class PetPhotoNavCallback(CallbackData, prefix="petnav"):
    pet_id: int
    index: int
    scope: str


class BackCallback(CallbackData, prefix="back"):
    target: str


class AdminActionCallback(CallbackData, prefix="admin"):
    action: str
    home: int = 0


class RemoveAdminCallback(CallbackData, prefix="rmadmin"):
    telegram_id: int


class AdminAnimalTypeCallback(CallbackData, prefix="admatype"):
    animal_type_id: int
    action: str


class AdminShelterCallback(CallbackData, prefix="admshel"):
    shelter_id: int
    action: str


class AdminPetCallback(CallbackData, prefix="admpet"):
    pet_id: int
    action: str
    index: int = 0


class AdminMoveCallback(CallbackData, prefix="admmove"):
    pet_id: int
    shelter_id: int
    action: str


class AdminPetTypeCallback(CallbackData, prefix="admptype"):
    animal_type_id: int


class AdminApplicationCallback(CallbackData, prefix="admappl"):
    application_id: int
    action: str


# ---------- USER KEYBOARDS ----------

def main_menu_keyboard(*, is_admin: bool = False):
    builder = InlineKeyboardBuilder()

    builder.button(
        text=icon_label("📝", "Сделать новую заявку"),
        callback_data=BrowseCallback(action="start"),
    )
    builder.button(
        text=icon_label("📋", "Статус заявок"),
        callback_data=UserMenuCallback(action="status"),
    )

    if is_admin:
        builder.button(
            text=icon_label("📥", "Заявки"),
            callback_data=AdminActionCallback(action="applications", home=1),
        )
        builder.button(
            text=icon_label("🏠", "Приюты"),
            callback_data=AdminActionCallback(action="shelters", home=1),
        )
        builder.button(
            text=icon_label("🐾", "Животные"),
            callback_data=AdminActionCallback(action="pets", home=1),
        )
        builder.button(
            text=icon_label("⚙️", "Админ"),
            callback_data=AdminActionCallback(action="menu"),
        )

    builder.adjust(1)

    return builder.as_markup()


def animal_types_keyboard(animal_types: list[str]):
    builder = InlineKeyboardBuilder()

    for index, animal_type in enumerate(animal_types):
        builder.button(
            text=icon_label(type_icon(animal_type), animal_type, width=_HALF_WIDTH),
            callback_data=AnimalTypeCallback(index=index),
        )

    builder.adjust(2)

    return builder.as_markup()


def cities_keyboard(cities: list[str]):
    builder = InlineKeyboardBuilder()

    for index, city in enumerate(cities):
        builder.button(
            text=icon_label("📍", city, width=_HALF_WIDTH),
            callback_data=CityCallback(index=index),
        )

    builder.button(
        text=BTN_BACK,
        callback_data=BackCallback(target="types"),
    )

    builder.adjust(*_grid(len(cities), 2))

    return builder.as_markup()


def shelters_keyboard(shelters: list[Shelter]):
    builder = InlineKeyboardBuilder()

    for shelter in shelters:
        builder.button(
            text=admin_button_text(
                f"{shelter.name} — {shelter.address}",
                "🏠",
            ),
            callback_data=ShelterCallback(
                shelter_id=shelter.id
            ),
        )

    builder.button(
        text=BTN_BACK,
        callback_data=BackCallback(target="cities"),
    )

    builder.adjust(1)

    return builder.as_markup()


def pets_keyboard(pets: list[Pet]):
    builder = InlineKeyboardBuilder()

    for pet in pets:
        builder.button(
            text=icon_label("🐾", pet.name, width=_HALF_WIDTH),
            callback_data=PetCallback(pet_id=pet.id),
        )

    builder.button(
        text=BTN_BACK,
        callback_data=BackCallback(target="shelters"),
    )

    builder.adjust(*_grid(len(pets), 2))

    return builder.as_markup()


def pet_details_keyboard(
    pet_id: int,
    *,
    photo_index: int = 0,
    photo_count: int = 0,
):
    builder = InlineKeyboardBuilder()

    if photo_count > 1:
        prev_index = (photo_index - 1) % photo_count
        next_index = (photo_index + 1) % photo_count
        builder.button(
            text="◀",
            callback_data=PetPhotoNavCallback(
                pet_id=pet_id,
                index=prev_index,
                scope="user",
            ),
        )
        builder.button(
            text="▶",
            callback_data=PetPhotoNavCallback(
                pet_id=pet_id,
                index=next_index,
                scope="user",
            ),
        )

    builder.button(
        text=icon_label("📝", "Оставить заявку"),
        callback_data=PetActionCallback(
            action="apply",
            pet_id=pet_id,
        ),
    )

    builder.button(
        text=BTN_BACK,
        callback_data=BackCallback(target="pets"),
    )

    if photo_count > 1:
        builder.adjust(2, 1, 1)
    else:
        builder.adjust(1)

    return builder.as_markup()


def confirm_application_keyboard(pet_id: int):
    builder = InlineKeyboardBuilder()

    builder.button(
        text=icon_label("✅", "Подтвердить заявку"),
        callback_data=PetActionCallback(
            action="confirm",
            pet_id=pet_id,
        ),
    )

    builder.button(
        text=BTN_BACK,
        callback_data=BackCallback(target="pet"),
    )

    builder.adjust(1)

    return builder.as_markup()


# ---------- ADMIN KEYBOARDS ----------

def admin_menu_keyboard(is_root: bool):
    builder = InlineKeyboardBuilder()

    builder.button(
        text=icon_label("📥", "Заявки"),
        callback_data=AdminActionCallback(
            action="applications"
        ),
    )

    builder.button(
        text=icon_label("🏠", "Приюты"),
        callback_data=AdminActionCallback(
            action="shelters"
        ),
    )

    builder.button(
        text=icon_label("🐾", "Животные"),
        callback_data=AdminActionCallback(
            action="pets"
        ),
    )

    builder.button(
        text=icon_label("🏷", "Типы животных"),
        callback_data=AdminActionCallback(
            action="animal_types"
        ),
    )

    if is_root:
        builder.button(
            text=icon_label("👥", "Дополнительные администраторы"),
            callback_data=AdminActionCallback(
                action="admins"
            ),
        )

    builder.adjust(1)

    return builder.as_markup()


def admin_ids_keyboard(admins: list[Admin]):
    builder = InlineKeyboardBuilder()

    for admin in admins:
        builder.button(
            text=icon_label("🗑", f"Удалить ID {admin.telegram_id}"),
            callback_data=RemoveAdminCallback(
                telegram_id=admin.telegram_id
            ),
        )

    builder.button(
        text=icon_label("➕", "Добавить администратора"),
        callback_data=AdminActionCallback(
            action="add_admin"
        ),
    )

    builder.button(
        text=BTN_BACK,
        callback_data=AdminActionCallback(
            action="menu"
        ),
    )

    builder.adjust(1)

    return builder.as_markup()


def cancel_add_admin_keyboard():
    builder = InlineKeyboardBuilder()

    builder.button(
        text=BTN_CANCEL,
        callback_data=AdminActionCallback(
            action="cancel_add"
        ),
    )

    return builder.as_markup()


def admin_animal_types_keyboard(animal_types: list[AnimalType]):
    builder = InlineKeyboardBuilder()

    for animal_type in animal_types:
        builder.button(
            text=icon_label(type_icon(animal_type.name), animal_type.name),
            callback_data=AdminAnimalTypeCallback(
                animal_type_id=animal_type.id,
                action="open",
            ),
        )

    builder.button(
        text=icon_label("➕", "Добавить тип"),
        callback_data=AdminActionCallback(
            action="add_animal_type"
        ),
    )

    builder.button(
        text=BTN_BACK,
        callback_data=AdminActionCallback(
            action="menu"
        ),
    )

    builder.adjust(1)

    return builder.as_markup()


def admin_animal_type_keyboard(animal_type_id: int, *, can_delete: bool):
    builder = InlineKeyboardBuilder()

    builder.button(
        text=icon_label("✏️", "Переименовать"),
        callback_data=AdminAnimalTypeCallback(
            animal_type_id=animal_type_id,
            action="rename",
        ),
    )

    if can_delete:
        builder.button(
            text=icon_label("🗑", "Удалить"),
            callback_data=AdminAnimalTypeCallback(
                animal_type_id=animal_type_id,
                action="delete",
            ),
        )

    builder.button(
        text=BTN_BACK_LIST,
        callback_data=AdminActionCallback(
            action="animal_types"
        ),
    )

    builder.adjust(1)

    return builder.as_markup()


def confirm_rename_animal_type_keyboard(animal_type_id: int):
    builder = InlineKeyboardBuilder()

    builder.button(
        text=icon_label("✅", "Да, переименовать"),
        callback_data=AdminAnimalTypeCallback(
            animal_type_id=animal_type_id,
            action="confirm_rename",
        ),
    )

    builder.button(
        text=BTN_CANCEL,
        callback_data=AdminAnimalTypeCallback(
            animal_type_id=animal_type_id,
            action="cancel_rename",
        ),
    )

    builder.adjust(1)

    return builder.as_markup()


def cancel_animal_type_input_keyboard():
    builder = InlineKeyboardBuilder()

    builder.button(
        text=BTN_CANCEL,
        callback_data=AdminActionCallback(
            action="cancel_animal_type"
        ),
    )

    return builder.as_markup()


def _grid(item_count: int, columns: int) -> list[int]:
    sizes = [columns] * (item_count // columns)
    if item_count % columns:
        sizes.append(item_count % columns)
    sizes.append(1)
    return sizes


def admin_button_text(text: str, icon: str | None = None) -> str:
    prefix = f"{icon} " if icon else ""
    limit = 64 - _units(prefix)
    if _units(text) > limit:
        kept: list[str] = []
        size = 0
        for char in text:
            char_size = _units(char)
            if size + char_size > limit - 1:
                break
            kept.append(char)
            size += char_size
        text = "".join(kept) + "…"
    return _pad_left(prefix + text, _FULL_WIDTH)


def admin_shelters_keyboard(
    shelters: list[Shelter],
    *,
    purpose: str,
    back_action: str = "menu",
):
    builder = InlineKeyboardBuilder()

    for shelter in shelters:
        builder.button(
            text=admin_button_text(
                f"{shelter.name} — {shelter.city}",
                "🏠",
            ),
            callback_data=AdminShelterCallback(
                shelter_id=shelter.id,
                action="open" if purpose == "manage" else "pets",
            ),
        )

    if purpose == "manage":
        builder.button(
            text=icon_label("➕", "Добавить приют"),
            callback_data=AdminActionCallback(action="add_shelter"),
        )

    builder.button(
        text=BTN_BACK,
        callback_data=AdminActionCallback(action=back_action),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_shelter_keyboard(shelter_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(
        text=icon_label("🐾", "Животные этого приюта"),
        callback_data=AdminShelterCallback(
            shelter_id=shelter_id,
            action="pets",
        ),
    )
    builder.button(
        text=icon_label("📍", "Изменить адрес"),
        callback_data=AdminShelterCallback(
            shelter_id=shelter_id,
            action="edit_address",
        ),
    )
    builder.button(
        text=icon_label("➕", "Добавить животное"),
        callback_data=AdminShelterCallback(
            shelter_id=shelter_id,
            action="add_pet",
        ),
    )
    builder.button(
        text=BTN_BACK,
        callback_data=AdminActionCallback(action="shelters"),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_pet_groups_keyboard(shelter_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(
        text=icon_label("🟢", "Не выданные"),
        callback_data=AdminShelterCallback(
            shelter_id=shelter_id,
            action="available",
        ),
    )
    builder.button(
        text=icon_label("📦", "Выданные"),
        callback_data=AdminShelterCallback(
            shelter_id=shelter_id,
            action="issued",
        ),
    )
    builder.button(
        text=icon_label("➕", "Добавить животное"),
        callback_data=AdminShelterCallback(
            shelter_id=shelter_id,
            action="add_pet",
        ),
    )
    builder.button(
        text=BTN_BACK,
        callback_data=AdminActionCallback(action="pets"),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_pets_keyboard(pets: list[Pet], shelter_id: int):
    builder = InlineKeyboardBuilder()
    for pet in pets:
        builder.button(
            text=admin_button_text(pet.name, "🐾"),
            callback_data=AdminPetCallback(pet_id=pet.id, action="open"),
        )
    builder.button(
        text=BTN_BACK,
        callback_data=AdminShelterCallback(
            shelter_id=shelter_id,
            action="pets",
        ),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_pet_keyboard(
    pet_id: int,
    shelter_id: int,
    *,
    issued: bool,
    photo_index: int = 0,
    photo_count: int = 0,
):
    builder = InlineKeyboardBuilder()
    if photo_count > 1:
        prev_index = (photo_index - 1) % photo_count
        next_index = (photo_index + 1) % photo_count
        builder.button(
            text="◀",
            callback_data=PetPhotoNavCallback(
                pet_id=pet_id,
                index=prev_index,
                scope="admin",
            ),
        )
        builder.button(
            text="▶",
            callback_data=PetPhotoNavCallback(
                pet_id=pet_id,
                index=next_index,
                scope="admin",
            ),
        )
    builder.button(
        text=icon_label("📷", "Добавить фото"),
        callback_data=AdminPetCallback(pet_id=pet_id, action="add_photo"),
    )
    if photo_count > 0:
        builder.button(
            text=icon_label("🗑", "Удалить это фото"),
            callback_data=AdminPetCallback(
                pet_id=pet_id,
                action="delete_photo",
                index=photo_index,
            ),
        )
    builder.button(
        text=icon_label("✏️", "Изменить описание"),
        callback_data=AdminPetCallback(pet_id=pet_id, action="edit_description"),
    )
    builder.button(
        text=icon_label("🚚", "Переместить"),
        callback_data=AdminPetCallback(pet_id=pet_id, action="move"),
    )
    builder.button(
        text=BTN_BACK_LIST,
        callback_data=AdminShelterCallback(
            shelter_id=shelter_id,
            action="issued" if issued else "available",
        ),
    )
    if photo_count > 1:
        builder.adjust(2, 1, 1, 1, 1, 1)
    else:
        builder.adjust(1)
    return builder.as_markup()


def finish_pet_photos_keyboard(pet_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(
        text=BTN_DONE,
        callback_data=AdminPetCallback(pet_id=pet_id, action="photos_done"),
    )
    builder.button(
        text=BTN_SKIP,
        callback_data=AdminPetCallback(pet_id=pet_id, action="photos_skip"),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_move_shelters_keyboard(pet_id: int, shelters: list[Shelter]):
    builder = InlineKeyboardBuilder()
    for shelter in shelters:
        builder.button(
            text=admin_button_text(
                f"{shelter.name} — {shelter.city}",
                "🏠",
            ),
            callback_data=AdminMoveCallback(
                pet_id=pet_id,
                shelter_id=shelter.id,
                action="pick",
            ),
        )
    builder.button(
        text=BTN_CANCEL,
        callback_data=AdminPetCallback(pet_id=pet_id, action="open"),
    )
    builder.adjust(1)
    return builder.as_markup()


def confirm_move_pet_keyboard(pet_id: int, shelter_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(
        text=icon_label("✅", "Да, переместить"),
        callback_data=AdminMoveCallback(
            pet_id=pet_id,
            shelter_id=shelter_id,
            action="confirm",
        ),
    )
    builder.button(
        text=BTN_CANCEL,
        callback_data=AdminPetCallback(pet_id=pet_id, action="open"),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_pet_types_keyboard(animal_types: list[AnimalType]):
    builder = InlineKeyboardBuilder()
    for animal_type in animal_types:
        builder.button(
            text=icon_label(type_icon(animal_type.name), animal_type.name),
            callback_data=AdminPetTypeCallback(
                animal_type_id=animal_type.id,
            ),
        )
    builder.button(
        text=BTN_CANCEL,
        callback_data=AdminActionCallback(action="cancel_catalog"),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_applications_keyboard(
    applications: list,
    *,
    decided: bool = False,
    back_action: str = "menu",
):
    builder = InlineKeyboardBuilder()
    for application in applications:
        pet_name = application.pet.name if application.pet else "питомец"
        label = admin_button_text(
            f"#{application.id} {pet_name} — {application.telegram_user_id}",
            "📄",
        )
        builder.button(
            text=label,
            callback_data=AdminApplicationCallback(
                application_id=application.id,
                action="open",
            ),
        )
    if not decided:
        builder.button(
            text=icon_label("📂", "Обработанные"),
            callback_data=AdminActionCallback(action="decided_applications"),
        )
        builder.button(
            text=BTN_BACK,
            callback_data=AdminActionCallback(action=back_action),
        )
    else:
        builder.button(
            text=BTN_BACK,
            callback_data=AdminActionCallback(action="applications"),
        )
    builder.adjust(1)
    return builder.as_markup()


def admin_application_keyboard(
    application_id: int,
    *,
    pending: bool,
    has_comment: bool,
):
    builder = InlineKeyboardBuilder()
    if pending:
        builder.button(
            text=icon_label("✅", "Выдать"),
            callback_data=AdminApplicationCallback(
                application_id=application_id,
                action="approve",
            ),
        )
        builder.button(
            text=icon_label("🚫", "Отклонить"),
            callback_data=AdminApplicationCallback(
                application_id=application_id,
                action="reject",
            ),
        )
    builder.button(
        text=icon_label(
            "💬",
            "Изменить комментарий" if has_comment else "Добавить комментарий",
        ),
        callback_data=AdminApplicationCallback(
            application_id=application_id,
            action="comment",
        ),
    )
    builder.button(
        text=BTN_BACK,
        callback_data=AdminActionCallback(
            action="applications" if pending else "decided_applications"
        ),
    )
    builder.adjust(1)
    return builder.as_markup()


def confirm_application_decision_keyboard(application_id: int, *, action: str):
    builder = InlineKeyboardBuilder()
    builder.button(
        text=icon_label("✅", "Да, уверен"),
        callback_data=AdminApplicationCallback(
            application_id=application_id,
            action=action,
        ),
    )
    builder.button(
        text=BTN_CANCEL,
        callback_data=AdminApplicationCallback(
            application_id=application_id,
            action="open",
        ),
    )
    builder.adjust(1)
    return builder.as_markup()


def cancel_catalog_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(
        text=BTN_CANCEL,
        callback_data=AdminActionCallback(action="cancel_catalog"),
    )
    return builder.as_markup()
