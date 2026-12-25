import os
import logging
import asyncio
import threading
import random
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

# Хранилища
games = {}       # user_id -> {"number": int, "attempts": int, "active": bool}
rps_scores = {}  # user_id -> {"win": 0, "lose": 0, "draw": 0}

# ====================== КЛАВИАТУРЫ =====================
def support_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🆘 Поддержка", url=f"https://t.me/{SUPPORT_USERNAME}")]
        ]
    )

def info_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎮 Игры", callback_data="games_menu")],
            [InlineKeyboardButton(text="📦 Хаб", callback_data="hub_open")],
            [InlineKeyboardButton(text="🆘 Поддержка", url=f"https://t.me/{SUPPORT_USERNAME}")],
        ]
    )

def games_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔢 Угадай число", callback_data="game_guess_start")],
            [InlineKeyboardButton(text="🪨 Камень, ножницы, бумага", callback_data="rps_start")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_info")],
        ]
    )

def hub_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📦 Отправить кружок", url=f"https://t.me/{SUPPORT_USERNAME}")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_info")],
        ]
    )

def back_to_games_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Ещё раз", callback_data="games_menu")],
            [InlineKeyboardButton(text="◀️ В меню игр", callback_data="games_menu")],
        ]
    )

def rps_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🪨 Камень", callback_data="rps_rock"),
                InlineKeyboardButton(text="✂️ Ножницы", callback_data="rps_scissors"),
                InlineKeyboardButton(text="📄 Бумага", callback_data="rps_paper"),
            ],
            [InlineKeyboardButton(text="◀️ В меню игр", callback_data="games_menu")],
        ]
    )

# ====================== ТЕКСТЫ ========================
def info_text() -> str:
    return (
        f"ℹ️ <b>{BOT_NAME}</b>\n\n"
        f"Доступные команды:\n"
        f"• <b>/start</b> или <b>привет</b> — приветствие\n"
        f"• <b>/info</b> — эта справка\n"
        f"• <b>/game</b> — меню мини-игр 🎮\n"
        f"• <b>/hub</b> — отправить кружок 📦\n\n"
        f"В меню игр доступно:\n"
        f"• 🔢 Угадай число\n"
        f"• 🪨 Камень, ножницы, бумага\n\n"
        f"Выбирай действие кнопкой ниже 👇"
    )

def games_menu_text() -> str:
    return (
        "🎮 <b>Меню игр</b>\n\n"
        "Выбери игру:\n"
        "• 🔢 <b>Угадай число</b> — я загадаю от 1 до 100\n"
        "• 🪨 <b>Камень, ножницы, бумага</b> — сыграем против меня"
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
        info_text(),
        reply_markup=info_keyboard(),
        parse_mode="HTML"
    )

@dp.message(Command("hub"))
async def hub_handler(message: Message):
    await message.answer(
        "Хочешь отправить кружок? ⭕\n"
        f"Отправляй прямо сюда @{SUPPORT_USERNAME}",
        reply_markup=hub_keyboard()
    )

@dp.message(Command("game"))
async def game_handler(message: Message):
    await message.answer(
        games_menu_text(),
        reply_markup=games_menu_keyboard(),
        parse_mode="HTML"
    )

# ---------- CALLBACK: меню ----------
@dp.callback_query(F.data == "games_menu")
async def cb_games_menu(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(
        games_menu_text(),
        reply_markup=games_menu_keyboard(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "hub_open")
async def cb_hub_open(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(
        "Хочешь отправить кружок? ⭕\n"
        f"Отправляй прямо сюда @{SUPPORT_USERNAME}",
        reply_markup=hub_keyboard()
    )

@dp.callback_query(F.data == "back_to_info")
async def cb_back_info(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(
        info_text(),
        reply_markup=info_keyboard(),
        parse_mode="HTML"
    )

# ---------- ИГРА 1: Угадай число ----------
async def start_guess(user_id: int, message: Message):
    games[user_id] = {"number": random.randint(1, 100), "attempts": 0, "active": True}
    await message.answer(
        "🔢 <b>Угадай число!</b>\n\n"
        "Я загадал число от <b>1 до 100</b>.\n"
        "Напиши свою догадку в чат 👇",
        parse_mode="HTML",
        reply_markup=back_to_games_keyboard()
    )

@dp.callback_query(F.data == "game_guess_start")
async def cb_guess_start(callback: CallbackQuery):
    await callback.answer()
    await start_guess(callback.from_user.id, callback.message)

@dp.message(F.text)
async def game_guess(message: Message):
    user_id = message.from_user.id
    if user_id not in games or not games[user_id]["active"]:
        return
    if message.text.startswith("/"):
        return
    try:
        guess = int(message.text.strip())
    except ValueError:
        await message.answer("Напиши число цифрами, например: <b>42</b>", parse_mode="HTML")
        return
    if guess < 1 or guess > 100:
        await message.answer("Число должно быть от 1 до 100 🙂")
        return

    game = games[user_id]
    game["attempts"] += 1

    if guess < game["number"]:
        await message.answer(f"⬆️ Больше! (попытка {game['attempts']})")
    elif guess > game["number"]:
        await message.answer(f"⬇️ Меньше! (попытка {game['attempts']})")
    else:
        attempts = game["attempts"]
        games.pop(user_id, None)
        await message.answer(
            f"🎉 <b>Угадал!</b>\n"
            f"Это было число <b>{guess}</b>.\n"
            f"Ты справился за <b>{attempts}</b> попыток!",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔁 Сыграть ещё", callback_data="game_guess_start")],
                [InlineKeyboardButton(text="◀️ В меню игр", callback_data="games_menu")],
            ])
        )

# ---------- ИГРА 2: Камень, ножницы, бумага ----------
RPS_CHOICES = {"rps_rock": "🪨 Камень", "rps_scissors": "✂️ Ножницы", "rps_paper": "📄 Бумага"}
RPS_BEAT = {"rps_rock": "rps_scissors", "rps_scissors": "rps_paper", "rps_paper": "rps_rock"}

@dp.callback_query(F.data == "rps_start")
async def cb_rps_start(callback: CallbackQuery):
    await callback.answer()
    scores = rps_scores.setdefault(callback.from_user.id, {"win": 0, "lose": 0, "draw": 0})
    await callback.message.answer(
        "🪨✂️📄 <b>Камень, ножницы, бумага!</b>\n\n"
        f"Твой счёт: 🏆 {scores['win']} · 💀 {scores['lose']} · 🤝 {scores['draw']}\n\n"
        "Выбирай свой ход 👇",
        parse_mode="HTML",
        reply_markup=rps_keyboard()
    )

@dp.callback_query(F.data.in_(["rps_rock", "rps_scissors", "rps_paper"]))
async def cb_rps_choice(callback: CallbackQuery):
    await callback.answer()
    user_choice = callback.data
    bot_choice = random.choice(["rps_rock", "rps_scissors", "rps_paper"])
    scores = rps_scores.setdefault(callback.from_user.id, {"win": 0, "lose": 0, "draw": 0})

    if user_choice == bot_choice:
        result = "🤝 <b>Ничья!</b>"
        scores["draw"] += 1
    elif RPS_BEAT[user_choice] == bot_choice:
        result = "🎉 <b>Ты победил!</b>"
        scores["win"] += 1
    else:
        result = "😢 <b>Ты проиграл!</b>"
        scores["lose"] += 1

    await callback.message.edit_text(
        f"Ты: {RPS_CHOICES[user_choice]}\n"
        f"Бот: {RPS_CHOICES[bot_choice]}\n\n"
        f"{result}\n\n"
        f"Твой счёт: 🏆 {scores['win']} · 💀 {scores['lose']} · 🤝 {scores['draw']}",
        parse_mode="HTML",
        reply_markup=rps_keyboard()
    )

# ====================== ЗАПУСК ========================
async def main():
    threading.Thread(target=run_flask, daemon=True).start()
    print("🤖 Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
