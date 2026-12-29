from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup


async def show_text(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    *,
    parse_mode: str | None = None,
) -> None:
    message = callback.message
    if message is None:
        return

    kwargs = {"reply_markup": reply_markup}
    if parse_mode:
        kwargs["parse_mode"] = parse_mode

    if message.photo or message.caption:
        try:
            await message.delete()
        except TelegramAPIError:
            pass
        await message.answer(text, **kwargs)
        return

    try:
        await message.edit_text(text, **kwargs)
    except TelegramBadRequest as error:
        if "message is not modified" in error.message:
            return
        try:
            await message.delete()
        except TelegramAPIError:
            pass
        await message.answer(text, **kwargs)
    except TelegramAPIError:
        await message.answer(text, **kwargs)
