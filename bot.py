import logging
import os
import random
import sqlite3
import sys
import time

import telebot
from dotenv import load_dotenv
from telebot import apihelper, types

# Настройка логирования
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ALLOWED_GROUP_ID = os.getenv("ALLOWED_GROUP_ID")
DB_PATH = os.getenv("DB_PATH", "parrot.db")

if not TOKEN:
    logger.error("TOKEN not found in .env")
    sys.exit(0)

proxy = os.getenv("PROXY") or ""
if proxy:
    logger.info("PROXY found in .env")
    apihelper.proxy = {"http": proxy, "https": proxy}

bot = telebot.TeleBot(TOKEN)

# Поддерживаемые типы контента, которые можно копировать/пересылать
SUPPORTED_MEDIA_TYPES = [
    "photo",
    "video",
    "document",
    "audio",
    "voice",
    "sticker",
    "animation",
    "video_note",
]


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
    key0 = types.InlineKeyboardButton(
        text="Запустить Heart bot", url="https://t.me/eight_of_march_heart_bot"
    )
    key1 = types.InlineKeyboardButton(
        text="Добавить меня в группу",
        url=f"https://t.me/{bot.get_me().username}?startgroup=true",
    )
    key2 = types.InlineKeyboardButton(
        text="Запустить бота Да/Нет", url="https://t.me/DA_HET_bot"
    )
    key3 = types.InlineKeyboardButton(
        text="Новости бота (канал)", url="https://t.me/channel_evoworld"
    )
    markup.add(key1)
    markup.add(key0)
    markup.add(key2)
    markup.add(key3)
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

    try:
        logger.info(f"Получено сообщение из чата {message.chat.id}")
        chat_id = message.chat.id

        # Определяем тип контента и сохраняем
        content_type = message.content_type
        if content_type == "text":
            save_message(chat_id, "text", message.text)
        elif content_type in SUPPORTED_MEDIA_TYPES:
            # Сохраняем message_id для последующего копирования
            save_message(chat_id, "media", str(message.message_id))
        else:
            # Неподдерживаемый тип (например, новые участники) – игнорируем
            logger.info(f"Пропущено сообщение типа {content_type}")
            return

        # С шансом 50% отправляем случайное сообщение из истории
        if random.random() < 0.67:
            row = get_random_message(chat_id)
            if row:
                msg_type, content = row
                if msg_type == "text":
                    try:
                        bot.send_message(chat_id, content)
                    except Exception as e:
                        logger.error(f"Ошибка отправки текста: {e}")
                else:
                    try:
                        bot.copy_message(
                            chat_id=chat_id,
                            from_chat_id=chat_id,
                            message_id=int(content),
                        )
                    except Exception as e:
                        logger.error(f"Ошибка копирования медиа: {e}")
    except Exception as e:
        logger.error(f"Непредвиденная ошибка в handle_group: {e}", exc_info=True)


# ---------- Запуск ----------
if __name__ == "__main__":
    init_db()
    logger.info("Бот запущен...")
    try:
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
    except KeyboardInterrupt:
        logger.info("Бот остановлен вручную")
        sys.exit(0)
