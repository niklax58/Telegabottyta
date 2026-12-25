import os
import logging
import asyncio
import threading

from flask import Flask
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
)

# ====================== НАСТРОЙКИ ======================
BOT_TOKEN = os.getenv("BOT_TOKEN", "ВСТАВЬ_СЮДА_ТОКЕН")
SUPPORT_USERNAME = "doxerrrs"
BOT_NAME = "МЫШЕЛОВКА УГАРА"

# ====================== FLASK (для Render) =============
flask_app = Flask(__name__)

@flask_app.route("/")
def health():
    return "Bot is running"

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    flask_app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)

# ====================== ИНИЦИАЛИЗАЦИЯ ==================
logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ====================== КЛАВИАТУРА =====================
def support_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text="🆘 Поддержка",
                url=f"https://t.me/{SUPPORT_USERNAME}"
            )]
        ]
    )

# ====================== ХЕНДЛЕРЫ =======================
@dp.message(F.text.lower() == "привет")
async def hello_handler(message: Message):
    name = message.from_user.first_name or "друг"
    await message.answer(
        f"Привет! {name} ты попал в бота от "
        f"{BOT_NAME}! тут есть много разных функций "
        f"напиши /info и тебе все напишут!",
        reply_markup=support_keyboard()
    )

@dp.message(Command("start"))
async def start_handler(message: Message):
    name = message.from_user.first_name or "друг"
    await message.answer(
        f"Привет! {name} ты попал в бота от "
        f"{BOT_NAME}! тут есть много разных функций "
        f"напиши /info и тебе все напишут!",
        reply_markup=support_keyboard()
    )

@dp.message(Command("info"))
async def info_handler(message: Message):
    await message.answer(
        f"ℹ️ <b>{BOT_NAME}</b>\n\n"
        f"Информация о боте скоро появится здесь.\n"
        f"А пока — загляни в поддержку 👇",
        reply_markup=support_keyboard(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "noop")
async def noop_handler(callback: CallbackQuery):
    await callback.answer()

# ====================== ЗАПУСК ========================
async def main():
    threading.Thread(target=run_flask, daemon=True).start()
    print("🤖 Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
