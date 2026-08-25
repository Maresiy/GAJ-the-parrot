import os
import random
import sqlite3
import sys
import time

import telebot
from dotenv import load_dotenv
from telebot import apihelper, types

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ALLOWED_GROUP_ID = os.getenv("ALLOWED_GROUP_ID")  # может быть None
DB_PATH = os.getenv("DB_PATH", "parrot.db")

if not TOKEN:
    print("TOKEN not found in .env")
    sys.exit(0)

proxy = os.getenv("PROXY") or ""
if proxy:
    print("PROXY found in .env")
    apihelper.proxy = {"http": proxy, "https": proxy}

bot = telebot.TeleBot(TOKEN)


# ---------- Работа с базой данных ----------
def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                type TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(chat_id)"
        )


def save_message(chat_id, msg_type, content):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO messages (chat_id, type, content) VALUES (?, ?, ?)",
            (chat_id, msg_type, content),
        )


def get_random_message(chat_id):
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT type, content FROM messages WHERE chat_id = ? ORDER BY RANDOM() LIMIT 1",
            (chat_id,),
        )
        return cur.fetchone()


# ---------- Приветствие ----------
def send_welcome(chat_id):
    markup = types.InlineKeyboardMarkup()
    button = types.InlineKeyboardButton(
        text="Добавить в группу",
        url=f"https://t.me/{bot.get_me().username}?startgroup=true",
    )
    markup.add(button)
    bot.send_message(
        chat_id,
        "Привет! Я попугай Гай. Добавь меня в чат и сделай админом, чтобы я мог общаться с тобой и твоими друзьями!",
        reply_markup=markup,
    )


# ---------- Обработчики сообщений ----------
@bot.message_handler(commands=["start"])
def handle_start(message):
    send_welcome(message.chat.id)


@bot.message_handler(func=lambda message: message.chat.type == "private")
def handle_private(message):
    send_welcome(message.chat.id)


@bot.message_handler(func=lambda message: message.chat.type in ["group", "supergroup"])
def handle_group(message):
    print(f"Получено сообщение из чата {message.chat.id}: {message.text}")
    # Игнорируем сообщения от ботов
    # Игнорируем команды
    if message.text and message.text.startswith("/"):
        return

    chat_id = message.chat.id

    # Если задан конкретный ID группы, проверяем его
    if ALLOWED_GROUP_ID:
        try:
            allowed_id = int(ALLOWED_GROUP_ID)
        except ValueError:
            allowed_id = None
        if allowed_id and chat_id != allowed_id:
            return

    # Сохраняем входящее сообщение в историю
    if message.text:
        save_message(chat_id, "text", message.text)
    else:
        save_message(chat_id, "media", str(message.message_id))

    # С шансом 50% отправляем случайное сообщение из истории
    if random.random() < 0.67:
        row = get_random_message(chat_id)
        if row:
            msg_type, content = row
            if msg_type == "text":
                bot.send_message(chat_id, content)
            else:
                try:
                    bot.copy_message(chat_id, chat_id, int(content))
                except Exception as e:
                    print(f"Не удалось скопировать медиа: {e}")


# ---------- Запуск ----------
if __name__ == "__main__":
    init_db()
    print("Бот запущен...")
    try:
        # Запускаем с автоматическим перезапуском при сетевых ошибках
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
    except KeyboardInterrupt:
        print("Бот остановлен вручную")
        sys.exit(0)
