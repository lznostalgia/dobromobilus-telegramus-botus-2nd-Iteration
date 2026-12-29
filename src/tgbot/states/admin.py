from aiogram.fsm.state import StatesGroup, State


class AdminStates(StatesGroup):
    waiting_for_admin_id = State()
    waiting_for_animal_type_name = State()
    waiting_for_animal_type_rename = State()
    waiting_for_shelter_name = State()
    waiting_for_shelter_city = State()
    waiting_for_shelter_address = State()
    waiting_for_shelter_new_address = State()
    waiting_for_pet_name = State()
    waiting_for_pet_description = State()
    waiting_for_pet_type = State()
    waiting_for_pet_photos = State()
    waiting_for_pet_description_edit = State()
    waiting_for_application_comment = State()