import os
import json
import logging
import asyncio
import threading
import random
import time
from datetime import datetime, timedelta

import httpx
from flask import Flask
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
)

# ====================== НАСТРОЙКИ ======================
BOT_TOKEN = os.getenv("BOT_TOKEN", "ВСТАВЬ_СЮДА_ТОКЕН")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")  # бесплатный ключ с console.groq.com
SUPPORT_USERNAME = "doxerrrs"
BOT_NAME = "МЫШЕЛОВКА УГАРА"
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))  # твой telegram id для админки

DATA_FILE = "data.json"

# ====================== FLASK ==========================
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

# ====================== ХРАНИЛИЩЕ ======================
def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"users": {}}

data = load_data()

def save_data():
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.warning(f"save_data: {e}")

def get_user(user_id: int, username: str = "", first_name: str = ""):
    uid = str(user_id)
    if uid not in data["users"]:
        data["users"][uid] = {
            "username": username or "",
            "first_name": first_name or "",
            "reg_date": datetime.now().isoformat(),
            "coins": 0,
            "xp": 0,
            "wins_guess": 0,
            "wins_rps": 0,
            "games_played": 0,
            "daily_last": "",
            "invited_by": None,
            "invites": 0,
            "achievements": [],
            "notes": [],
            "todo": [],
            "reminders": []
        }
        save_data()
    return data["users"][uid]

# Хранилища активных игр/таймеров
games = {}       # user_id -> {"number", "attempts", "active"}
rps_scores = {}  # user_id -> {"win","lose","draw"}
reminders = {}   # user_id -> list of tasks (в памяти на сессию)

# ====================== КЛАВИАТУРЫ =====================
def support_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🆘 Поддержка", url=f"https://t.me/{SUPPORT_USERNAME}")]
    ])

def info_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎮 Игры", callback_data="games_menu")],
        [InlineKeyboardButton(text="👤 Профиль", callback_data="profile_open")],
        [InlineKeyboardButton(text="🏆 Топ", callback_data="top_open")],
        [InlineKeyboardButton(text="📦 Хаб", callback_data="hub_open")],
        [InlineKeyboardButton(text="🆘 Поддержка", url=f"https://t.me/{SUPPORT_USERNAME}")],
    ])

def games_menu_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔢 Угадай число", callback_data="game_guess_start")],
        [InlineKeyboardButton(text="🪨 Камень, ножницы, бумага", callback_data="rps_start")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_info")],
    ])

def hub_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📦 Отправить кружок", url=f"https://t.me/{SUPPORT_USERNAME}")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_info")],
    ])

def rps_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🪨 Камень", callback_data="rps_rock"),
            InlineKeyboardButton(text="✂️ Ножницы", callback_data="rps_scissors"),
            InlineKeyboardButton(text="📄 Бумага", callback_data="rps_paper"),
        ],
        [InlineKeyboardButton(text="◀️ В меню игр", callback_data="games_menu")],
    ])

def back_to_info_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_info")]
    ])

def profile_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎁 Ежедневный бонус", callback_data="daily_open")],
        [InlineKeyboardButton(text="👥 Пригласить друга", callback_data="invite_open")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_info")],
    ])

def top_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏆 КНБ", callback_data="top_rps")],
        [InlineKeyboardButton(text="🔢 Угадай число", callback_data="top_guess")],
        [InlineKeyboardButton(text="💰 Монеты", callback_data="top_coins")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_info")],
    ])

# ====================== ТЕКСТЫ =========================
def info_text():
    return (
        f"ℹ️ <b>{BOT_NAME}</b>\n\n"
        f"<b>Основные команды:</b>\n"
        f"• /start или <b>привет</b> — приветствие\n"
        f"• /info — эта справка\n"
        f"• /game — меню мини-игр 🎮\n"
        f"• /hub — отправить кружок 📦\n\n"
        f"<b>Профиль и прогресс:</b>\n"
        f"• /profile — профиль 👤\n"
        f"• /top — таблица лидеров 🏆\n"
        f"• /daily — ежедневный бонус 🎁\n"
        f"• /invite — реферальная ссылка 👥\n\n"
        f"<b>Утилиты:</b>\n"
        f"• /random — случайный факт 🎲\n"
        f"• /weather город — погода 🌤\n"
        f"• /rate — курсы валют 💱\n"
        f"• /crypto — курс крипты 🪙\n"
        f"• /translate текст — перевод 🌍\n"
        f"• /qr текст — QR-код 📷\n"
        f"• /remind 10m текст — напоминание ⏰\n"
        f"• /note текст — заметка 📝\n"
        f"• /notes — список заметок\n"
        f"• /todo текст — список дел ✅\n"
        f"• /todos — список дел\n"
        f"• /pomodoro — таймер Помодоро 🍅\n\n"
        f"<b>Развлечения:</b>\n"
        f"• /draw текст — ИИ-картинка 🎨\n"
        f"• /ai текст — вопрос ИИ 🤖\n"
        f"• /poll вопрос | вар1 | вар2 — опрос 📊\n\n"
        f"Выбирай действие кнопкой ниже 👇"
    )

def games_menu_text():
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
        f"Привет! {name} ты попал в бота от {BOT_NAME}! "
        f"тут есть много разных функций напиши /info и тебе все напишут!",
        reply_markup=support_keyboard()
    )

@dp.message(Command("start"))
async def start_handler(message: Message):
    get_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    # обработка реферальной ссылки
    parts = message.text.split()
    if len(parts) > 1 and parts[1].startswith("ref_"):
        ref_id = parts[1].replace("ref_", "")
        if ref_id != str(message.from_user.id):
            ref_user = data["users"].get(ref_id)
            if ref_user:
                me = get_user(message.from_user.id)
                if me.get("invited_by") is None:
                    me["invited_by"] = ref_id
                    ref_user["invites"] += 1
                    ref_user["coins"] += 10
                    save_data()
                    try:
                        await bot.send_message(int(ref_id), "👥 По твоей ссылке пришёл новый друг! +10 монет")
                    except Exception:
                        pass
    name = message.from_user.first_name or "друг"
    await message.answer(
        f"Привет! {name} ты попал в бота от {BOT_NAME}! "
        f"тут есть много разных функций напиши /info и тебе все напишут!",
        reply_markup=support_keyboard()
    )

@dp.message(Command("info"))
async def info_handler(message: Message):
    await message.answer(info_text(), reply_markup=info_keyboard(), parse_mode="HTML")

@dp.message(Command("hub"))
async def hub_handler(message: Message):
    await message.answer(
        "Хочешь отправить кружок? ⭕\n"
        f"Отправляй прямо сюда @{SUPPORT_USERNAME}",
        reply_markup=hub_keyboard()
    )

@dp.message(Command("game"))
async def game_handler(message: Message):
    await message.answer(games_menu_text(), reply_markup=games_menu_keyboard(), parse_mode="HTML")

# ---------- CALLBACK: меню ----------
@dp.callback_query(F.data == "games_menu")
async def cb_games_menu(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(games_menu_text(), reply_markup=games_menu_keyboard(), parse_mode="HTML")

@dp.callback_query(F.data == "hub_open")
async def cb_hub(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(
        "Хочешь отправить кружок? ⭕\n"
        f"Отправляй прямо сюда @{SUPPORT_USERNAME}",
        reply_markup=hub_keyboard()
    )

@dp.callback_query(F.data == "back_to_info")
async def cb_back_info(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(info_text(), reply_markup=info_keyboard(), parse_mode="HTML")

# ---------- ПРОФИЛЬ ----------
def profile_text(user_id: int) -> str:
    u = get_user(user_id)
    achievements = u.get("achievements", [])
    ach_list = ", ".join(achievements) if achievements else "пока нет"
    return (
        f"👤 <b>Профиль</b>\n\n"
        f"Имя: <b>{u['first_name']}</b>\n"
        f"Username: @{u['username'] or '—'}\n"
        f"Дата регистрации: {u['reg_date'][:10]}\n\n"
        f"💰 Монеты: <b>{u['coins']}</b>\n"
        f"⭐ XP: <b>{u['xp']}</b>\n"
        f"🏆 Побед в угадай число: <b>{u['wins_guess']}</b>\n"
        f"🏆 Побед в КНБ: <b>{u['wins_rps']}</b>\n"
        f"🎮 Всего игр: <b>{u['games_played']}</b>\n"
        f"👥 Приглашено: <b>{u['invites']}</b>\n\n"
        f"🏅 Достижения: {ach_list}"
    )

@dp.message(Command("profile"))
async def profile_handler(message: Message):
    get_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    await message.answer(profile_text(message.from_user.id), reply_markup=profile_keyboard(), parse_mode="HTML")

@dp.callback_query(F.data == "profile_open")
async def cb_profile(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(profile_text(callback.from_user.id), reply_markup=profile_keyboard(), parse_mode="HTML")

# ---------- ЕЖЕДНЕВНЫЙ БОНУС ----------
@dp.message(Command("daily"))
async def daily_handler(message: Message):
    await give_daily(message.from_user.id, message)

@dp.callback_query(F.data == "daily_open")
async def cb_daily(callback: CallbackQuery):
    await callback.answer()
    await give_daily(callback.from_user.id, callback.message)

async def give_daily(user_id: int, message: Message):
    u = get_user(user_id)
    today = datetime.now().date().isoformat()
    if u.get("daily_last") == today:
        await message.answer("🎁 Ты уже получил сегодняшний бонус. Приходи завтра!")
        return
    reward = random.randint(5, 20)
    u["coins"] += reward
    u["daily_last"] = today
    save_data()
    await message.answer(f"🎁 Ежедневный бонус: <b>+{reward} монет</b>!", parse_mode="HTML")

# ---------- РЕФЕРАЛЫ ----------
@dp.message(Command("invite"))
async def invite_handler(message: Message):
    await send_invite(message.from_user.id, message)

@dp.callback_query(F.data == "invite_open")
async def cb_invite(callback: CallbackQuery):
    await callback.answer()
    await send_invite(callback.from_user.id, callback.message)

async def send_invite(user_id: int, message: Message):
    me = await bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{user_id}"
    u = get_user(user_id)
    await message.answer(
        f"👥 <b>Пригласи друга!</b>\n\n"
        f"Твоя ссылка:\n<code>{link}</code>\n\n"
        f"За каждого друга ты получишь <b>+10 монет</b>.\n"
        f"Уже приглашено: <b>{u['invites']}</b>",
        parse_mode="HTML"
    )

# ---------- ТОП ----------
def top_text(kind: str) -> str:
    users = list(data["users"].items())
    if kind == "rps":
        title = "🏆 Топ по КНБ"
        key = lambda x: x[1].get("wins_rps", 0)
    elif kind == "guess":
        title = "🏆 Топ по Угадай число"
        key = lambda x: x[1].get("wins_guess", 0)
    else:
        title = "💰 Топ по монетам"
        key = lambda x: x[1].get("coins", 0)
    top = sorted(users, key=key, reverse=True)[:10]
    lines = [title, ""]
    for i, (uid, u) in enumerate(top, 1):
        name = u.get("first_name") or u.get("username") or "игрок"
        val = key((uid, u))
        lines.append(f"{i}. {name} — {val}")
    if len(lines) == 2:
        lines.append("Пока пусто.")
    return "\n".join(lines)

@dp.message(Command("top"))
async def top_handler(message: Message):
    await message.answer(top_text("coins"), reply_markup=top_keyboard())

@dp.callback_query(F.data == "top_open")
async def cb_top(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(top_text("coins"), reply_markup=top_keyboard())

@dp.callback_query(F.data == "top_rps")
async def cb_top_rps(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(top_text("rps"), reply_markup=top_keyboard())

@dp.callback_query(F.data == "top_guess")
async def cb_top_guess(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(top_text("guess"), reply_markup=top_keyboard())

@dp.callback_query(F.data == "top_coins")
async def cb_top_coins(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(top_text("coins"), reply_markup=top_keyboard())

# ---------- ИГРА 1: УГАДАЙ ЧИСЛО ----------
async def start_guess(user_id: int, message: Message):
    games[user_id] = {"number": random.randint(1, 100), "attempts": 0, "active": True}
    await message.answer(
        "🔢 <b>Угадай число!</b>\n\nЯ загадал число от <b>1 до 100</b>.\nНапиши свою догадку в чат 👇",
        parse_mode="HTML",
        reply_markup=back_to_info_kb()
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
        u = get_user(user_id)
        u["wins_guess"] += 1
        u["games_played"] += 1
        reward = max(1, 20 - attempts)
        u["coins"] += reward
        u["xp"] += 10
        save_data()
        await message.answer(
            f"🎉 <b>Угадал!</b>\nЭто было число <b>{guess}</b>.\n"
            f"Ты справился за <b>{attempts}</b> попыток!\n💰 Награда: +{reward} монет",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔁 Сыграть ещё", callback_data="game_guess_start")],
                [InlineKeyboardButton(text="◀️ В меню игр", callback_data="games_menu")],
            ])
        )

# ---------- ИГРА 2: КНБ ----------
RPS_CHOICES = {"rps_rock": "🪨 Камень", "rps_scissors": "✂️ Ножницы", "rps_paper": "📄 Бумага"}
RPS_BEAT = {"rps_rock": "rps_scissors", "rps_scissors": "rps_paper", "rps_paper": "rps_rock"}

@dp.callback_query(F.data == "rps_start")
async def cb_rps_start(callback: CallbackQuery):
    await callback.answer()
    scores = rps_scores.setdefault(callback.from_user.id, {"win": 0, "lose": 0, "draw": 0})
    await callback.message.answer(
        "🪨✂️📄 <b>Камень, ножницы, бумага!</b>\n\n"
        f"Твой счёт: 🏆 {scores['win']} · 💀 {scores['lose']} · 🤝 {scores['draw']}\n\nВыбирай ход 👇",
        parse_mode="HTML", reply_markup=rps_keyboard()
    )

@dp.callback_query(F.data.in_(["rps_rock", "rps_scissors", "rps_paper"]))
async def cb_rps_choice(callback: CallbackQuery):
    await callback.answer()
    user_choice = callback.data
    bot_choice = random.choice(["rps_rock", "rps_scissors", "rps_paper"])
    scores = rps_scores.setdefault(callback.from_user.id, {"win": 0, "lose": 0, "draw": 0})
    if user_choice == bot_choice:
        result = "🤝 <b>Ничья!</b>"; scores["draw"] += 1
    elif RPS_BEAT[user_choice] == bot_choice:
        result = "🎉 <b>Ты победил!</b>"; scores["win"] += 1
        u = get_user(callback.from_user.id)
        u["wins_rps"] += 1; u["games_played"] += 1; u["coins"] += 3; u["xp"] += 5
        save_data()
    else:
        result = "😢 <b>Ты проиграл!</b>"; scores["lose"] += 1
        u = get_user(callback.from_user.id); u["games_played"] += 1; save_data()
    await callback.message.edit_text(
        f"Ты: {RPS_CHOICES[user_choice]}\nБот: {RPS_CHOICES[bot_choice]}\n\n{result}\n\n"
        f"Твой счёт: 🏆 {scores['win']} · 💀 {scores['lose']} · 🤝 {scores['draw']}",
        parse_mode="HTML", reply_markup=rps_keyboard()
    )

# ---------- СЛУЧАЙНЫЙ КОНТЕНТ ----------
FACTS = [
    "Мёд не портится — археологи находили съедобный мёд в гробницах возрастом 3000 лет.",
    "Осьминог имеет три сердца и голубую кровь.",
    "Бананы — это ягоды, а малина — нет.",
    "Венера вращается вокруг своей оси медленнее, чем вокруг Солнца.",
    "Кошки не чувствуют сладкого вкуса.",
    "У улитки около 25 000 зубов.",
    "Колибри — единственная птица, которая может летать назад.",
    "Молния нагревает воздух до 30 000 °C — в 5 раз горячее поверхности Солнца.",
    "У человека 300 костей при рождении, а у взрослого — 206.",
    "Луна удаляется от Земли на 3.8 см в год."
]

@dp.message(Command("random"))
async def random_handler(message: Message):
    await message.answer("🎲 <b>Случайный факт:</b>\n\n" + random.choice(FACTS), parse_mode="HTML")

# ---------- ПОГОДА ----------
@dp.message(Command("weather"))
async def weather_handler(message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("Напиши: <code>/weather Москва</code>", parse_mode="HTML")
        return
    city = args[1].strip()
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            geo = await client.get("https://geocoding-api.open-meteo.com/v1/search", params={"name": city, "count": 1, "language": "ru"})
            g = geo.json()
            if not g.get("results"):
                await message.answer("Город не найден 🤔")
                return
            lat = g["results"][0]["latitude"]; lon = g["results"][0]["longitude"]
            name = g["results"][0]["name"]
            w = await client.get("https://api.open-meteo.com/v1/forecast", params={
                "latitude": lat, "longitude": lon,
                "current": "temperature_2m,wind_speed_10m,weather_code"
            })
            cur = w.json()["current"]
            temp = cur["temperature_2m"]; wind = cur["wind_speed_10m"]; code = cur["weather_code"]
            desc = weather_desc(code)
            await message.answer(
                f"🌤 <b>Погода в {name}</b>\n\n"
                f"Температура: <b>{temp}°C</b>\n"
                f"Ветер: <b>{wind} км/ч</b>\n"
                f"Состояние: {desc}",
                parse_mode="HTML"
            )
    except Exception as e:
        logging.warning(e)
        await message.answer("Не удалось получить погоду 😕 Попробуй позже.")

def weather_desc(code: int) -> str:
    if code == 0: return "Ясно ☀️"
    if code in (1, 2): return "Малооблачно 🌤"
    if code == 3: return "Пасмурно ☁️"
    if code in (45, 48): return "Туман 🌫"
    if code in (51, 53, 55): return "Морось 🌦"
    if code in (61, 63, 65): return "Дождь 🌧"
    if code in (71, 73, 75): return "Снег ❄️"
    if code in (80, 81, 82): return "Ливень ⛈"
    if code in (95, 96, 99): return "Гроза ⚡"
    return "Неизвестно"

# ---------- КУРС ВАЛЮТ ----------
@dp.message(Command("rate"))
async def rate_handler(message: Message):
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get("https://open.er-api.com/v6/latest/USD")
            rates = r.json().get("rates", {})
            if not rates:
                await message.answer("Не удалось получить курсы 😕")
                return
            rub = rates.get("RUB"); eur = rates.get("EUR"); cny = rates.get("CNY"); kzt = rates.get("KZT")
            await message.answer(
                f"💱 <b>Курсы валют (к 1 USD)</b>\n\n"
                f"🇷🇺 RUB: <b>{rub:.2f}</b>\n"
                f"🇪🇺 EUR: <b>{eur:.2f}</b>\n"
                f"🇨🇳 CNY: <b>{cny:.2f}</b>\n"
                f"🇰🇿 KZT: <b>{kzt:.2f}</b>",
                parse_mode="HTML"
            )
    except Exception as e:
        logging.warning(e)
        await message.answer("Ошибка получения курсов 😕")

# ---------- КРИПТА ----------
@dp.message(Command("crypto"))
async def crypto_handler(message: Message):
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get("https://api.coingecko.com/api/v3/simple/price", params={
                "ids": "bitcoin,ethereum,toncoin,solana,dogecoin",
                "vs_currencies": "usd,rub"
            })
            c = r.json()
            lines = ["🪙 <b>Курсы криптовалют</b>\n"]
            names = {"bitcoin": "₿ Bitcoin", "ethereum": "Ξ Ethereum", "toncoin": "💎 Toncoin", "solana": "◎ Solana", "dogecoin": "Ð Dogecoin"}
            for k, v in c.items():
                usd = v.get("usd", 0); rub = v.get("rub", 0)
                lines.append(f"{names.get(k, k)}: <b>${usd}</b> / {rub:.0f} ₽")
            await message.answer("\n".join(lines), parse_mode="HTML")
    except Exception as e:
        logging.warning(e)
        await message.answer("Не удалось получить курсы крипты 😕")

# ---------- ПЕРЕВОД ----------
@dp.message(Command("translate"))
async def translate_handler(message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("Напиши: <code>/translate hello world</code> (переведёт на русский)", parse_mode="HTML")
        return
    text = args[1].strip()
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get("https://api.mymemory.translated.net/get", params={"q": text, "langpair": "en|ru"})
            tr = r.json()["responseData"]["translatedText"]
            await message.answer(f"🌍 <b>Перевод:</b>\n\n{tr}", parse_mode="HTML")
    except Exception as e:
        logging.warning(e)
        await message.answer("Не удалось перевести 😕")

# ---------- QR-КОД ----------
@dp.message(Command("qr"))
async def qr_handler(message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("Напиши: <code>/qr https://example.com</code>", parse_mode="HTML")
        return
    text = args[1].strip()
    url = "https://api.qrserver.com/v1/create-qr-code/?size=300x300&data=" + text
    await message.answer_photo(url, caption=f"📷 QR-код для:\n<code>{text}</code>", parse_mode="HTML")

# ---------- НАПОМИНАНИЕ ----------
@dp.message(Command("remind"))
async def remind_handler(message: Message):
    args = message.text.split(maxsplit=2)
    if len(args) < 3:
        await message.answer("Напиши: <code>/remind 10m купить хлеб</code>\nЕдиницы: s, m, h", parse_mode="HTML")
        return
    time_str = args[1].lower(); text = args[2]
    m = 1
    if time_str.endswith("m"): m = 60
    elif time_str.endswith("h"): m = 3600
    elif time_str.endswith("s"): m = 1
    else:
        await message.answer("Не понял время. Пример: <code>/remind 10m текст</code>", parse_mode="HTML")
        return
    try:
        seconds = int(time_str[:-1]) * m
    except ValueError:
        await message.answer("Не понял время. Пример: <code>/remind 10m текст</code>", parse_mode="HTML")
        return
    await message.answer(f"⏰ Напомню через {time_str}: <b>{text}</b>", parse_mode="HTML")
    async def rem():
        await asyncio.sleep(seconds)
        try:
            await message.answer(f"⏰ <b>Напоминание:</b> {text}", parse_mode="HTML")
        except Exception:
            pass
    asyncio.create_task(rem())

# ---------- ЗАМЕТКИ ----------
@dp.message(Command("note"))
async def note_handler(message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("Напиши: <code>/note купить молоко</code>", parse_mode="HTML")
        return
    text = args[1].strip()
    u = get_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    u["notes"].append({"text": text, "date": datetime.now().isoformat()})
    save_data()
    await message.answer(f"📝 Заметка сохранена: <b>{text}</b>", parse_mode="HTML")

@dp.message(Command("notes"))
async def notes_handler(message: Message):
    u = get_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    if not u["notes"]:
        await message.answer("📝 Заметок пока нет. Добавь: <code>/note текст</code>", parse_mode="HTML")
        return
    lines = ["📝 <b>Твои заметки:</b>\n"]
    for i, n in enumerate(u["notes"], 1):
        lines.append(f"{i}. {n['text']} <i>({n['date'][:10]})</i>")
    await message.answer("\n".join(lines), parse_mode="HTML")

# ---------- СПИСОК ДЕЛ ----------
@dp.message(Command("todo"))
async def todo_handler(message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("Напиши: <code>/todo купить хлеб</code>", parse_mode="HTML")
        return
    text = args[1].strip()
    u = get_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    u["todo"].append({"text": text, "done": False})
    save_data()
    await message.answer(f"✅ Добавлено в список дел: <b>{text}</b>", parse_mode="HTML")

@dp.message(Command("todos"))
async def todos_handler(message: Message):
    u = get_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    if not u["todo"]:
        await message.answer("✅ Список дел пуст. Добавь: <code>/todo текст</code>", parse_mode="HTML")
        return
    lines = ["✅ <b>Твои дела:</b>\n"]
    for i, t in enumerate(u["todo"], 1):
        mark = "☑️" if t["done"] else "⬜"
        lines.append(f"{i}. {mark} {t['text']}")
    lines.append("\nЧтобы отметить выполненным: <code>/done 1</code>")
    await message.answer("\n".join(lines), parse_mode="HTML")

@dp.message(Command("done"))
async def done_handler(message: Message):
    args = message.text.split()
    if len(args) < 2 or not args[1].isdigit():
        await message.answer("Напиши номер: <code>/done 1</code>", parse_mode="HTML")
        return
    idx = int(args[1]) - 1
    u = get_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    if 0 <= idx < len(u["todo"]):
        u["todo"][idx]["done"] = True
        save_data()
        await message.answer(f"☑️ Отмечено: <b>{u['todo'][idx]['text']}</b>", parse_mode="HTML")
    else:
        await message.answer("Такого номера нет 🤔")

# ---------- ПОМОДОРО ----------
@dp.message(Command("pomodoro"))
async def pomodoro_handler(message: Message):
    await message.answer("🍅 Таймер Помодоро запущен на 25 минут. Работаем!")
    async def timer():
        await asyncio.sleep(25 * 60)
        try:
            await message.answer("🍅 25 минут прошло! Сделай перерыв 5 минут ☕")
        except Exception:
            pass
    asyncio.create_task(timer())

# ---------- ИИ-КАРТИНКА ----------
@dp.message(Command("draw"))
async def draw_handler(message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("Напиши: <code>/draw кот в космосе</code>", parse_mode="HTML")
        return
    prompt = args[1].strip()
    url = f"https://image.pollinations.ai/prompt/{httpx.URL(prompt).raw_path.decode()}?width=768&height=768&nologo=true"
    await message.answer("🎨 Рисую...")
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.get(url)
            if r.status_code == 200:
                await message.answer_photo(r.content, caption=f"🎨 {prompt}")
            else:
                await message.answer("Не удалось нарисовать 😕")
    except Exception as e:
        logging.warning(e)
        await message.answer("Не удалось нарисовать 😕")

# ---------- AI-ЧАТ ----------
@dp.message(Command("ai"))
async def ai_handler(message: Message):
    if not GROQ_API_KEY:
        await message.answer("🤖 AI-чат не настроен. Добавь переменную GROQ_API_KEY на Render (бесплатный ключ: console.groq.com)")
        return
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("Напиши: <code>/ai расскажи анекдот</code>", parse_mode="HTML")
        return
    prompt = args[1].strip()
    await message.answer("🤔 Думаю...")
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                json={
                    "model": "llama-3.1-8b-instant",
                    "messages": [
                        {"role": "system", "content": "Ты дружелюбный помощник в Telegram-боте. Отвечай кратко, по-русски."},
                        {"role": "user", "content": prompt}
                    ],
                    "max_tokens": 512
                }
            )
            answer = r.json()["choices"][0]["message"]["content"]
            await message.answer(f"🤖 {answer}")
    except Exception as e:
        logging.warning(e)
        await message.answer("Не удалось получить ответ от AI 😕")

# ---------- ОПРОС ----------
@dp.message(Command("poll"))
async def poll_handler(message: Message):
    parts = [p.strip() for p in message.text[len("/poll"):].strip().split("|")]
    if len(parts) < 3:
        await message.answer("Формат: <code>/poll Вопрос | Вариант1 | Вариант2 | ...</code>", parse_mode="HTML")
        return
    question = parts[0]
    options = parts[1:]
    # В Telegram Bot API нативный опрос — через send_poll, но aiogram требует 2–10 вариантов.
    try:
        await bot.send_poll(
            chat_id=message.chat.id,
            question=question,
            options=options[:10],
            is_anonymous=False
        )
    except Exception as e:
        logging.warning(e)
        await message.answer("Не удалось создать опрос 😕")

# ---------- АДМИН ----------
@dp.message(Command("admin"))
async def admin_handler(message: Message):
    if ADMIN_ID == 0 or message.from_user.id != ADMIN_ID: 8626245869
        return
    total_users = len(data["users"])
    total_coins = sum(u.get("coins", 0) for u in data["users"].values())
    await message.answer(
        f"🛠 <b>Админ-панель</b>\n\n"
        f"👥 Пользователей: <b>{total_users}</b>\n"
        f"💰 Всего монет: <b>{total_coins}</b>\n\n"
        f"Команды:\n"
        f"• <code>/broadcast текст</code> — рассылка всем",
        parse_mode="HTML"
    )

@dp.message(Command("broadcast"))
async def broadcast_handler(message: Message):
    if ADMIN_ID == 0 or message.from_user.id != ADMIN_ID:
        return
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("Напиши: <code>/broadcast текст</code>", parse_mode="HTML")
        return
    text = args[1]
    ok = 0; fail = 0
    for uid in list(data["users"].keys()):
        try:
            await bot.send_message(int(uid), f"📢 <b>Сообщение от админа:</b>\n\n{text}", parse_mode="HTML")
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)
    await message.answer(f"✅ Отправлено: {ok}, ошибок: {fail}")

# ====================== ЗАПУСК ========================
async def main():
    threading.Thread(target=run_flask, daemon=True).start()
    print("🤖 Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
