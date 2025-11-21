import logging
import telebot
from telebot.types import ReplyKeyboardMarkup, KeyboardButton
import requests
import os
from dotenv import load_dotenv

DEBUG = False   # Режим отладки

# ==================== ЛОГИРОВАНИЕ ====================
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler('bot.log', encoding='utf-8'),  # Логи в файл
        logging.StreamHandler()  # Логи в консоль
    ]
)
logger = logging.getLogger(__name__)

# ==================== КОНФИГУРАЦИЯ ====================
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"

bot = telebot.TeleBot(BOT_TOKEN)

user_sessions = {}

# ==================== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ====================


def reset_user_context(user_id: int):
    """Сбрасывает контекст диалога для пользователя"""
    user_sessions[user_id] = [
        {"role": "system", "content": """
         Ты полезный помощник. Отвечай на русском языке. 
         Не используй '#', '**' и '*' для выделения текста.
         """}
    ]
    logger.info(f"Контекст сброшен для пользователя {user_id}")


def get_ai_response(messages: list) -> str:
    """Получает ответ от нейросети"""
    if DEBUG:
        return "Это тестовый ответ в режиме отладки."

    try:
        logger.info(
            f"""Отправка запроса к нейросети: {len(messages)}
              сообщений в истории
            """)

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
        }

        data = {
            "model": "deepseek-chat",
            "messages": messages,
            "max_tokens": 1024,
            "temperature": 0.7,
            "stream": False
        }

        response = requests.post(
            DEEPSEEK_API_URL, headers=headers, json=data, timeout=30)

        if response.status_code == 200:
            result = response.json()
            logger.info("Успешный ответ от нейросети")
            return result['choices'][0]['message']['content'].strip()
        else:
            logger.error(
                f"Ошибка нейросети: {response.status_code} - {response.text}")

            if response.status_code == 429:
                return "Превышен лимит запросов."
            elif response.status_code == 401:
                return "Ошибка c API ключом."
            elif response.status_code >= 500:
                return "Проблемы с ботом."
            else:
                return f"Ошибка API: {response.status_code}"

    except requests.exceptions.Timeout:
        logger.error("Таймаут")
        return "Таймаут при подключении к сервису"

    except requests.exceptions.ConnectionError:
        logger.error("Ошибка подключения")
        return "Ошибка подключения к нейросети"

    except Exception as e:
        logger.error(f"Неизвестная ошибка: {e}")
        return "Произошла ошибка при генерации ответа."


def clean_response(text: str) -> str:
    """Очищает ответ от нежелательных символов"""
    while '#' in text:
        text = text.replace('#', '')

    while '*' in text:
        text = text.replace('*', '')

    return text.strip()


def create_keyboard():
    """Создает клавиатуру с кнопкой 'Новый запрос'"""
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(KeyboardButton("/start"))
    keyboard.add(KeyboardButton("/help"))
    return keyboard

# ==================== ОБРАБОТЧИКИ КОМАНД ====================


@bot.message_handler(commands=['start'])
def start_command(message):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    logger.info(f"Пользователь {user_id} запустил бота командой /start")

    reset_user_context(user_id)

    bot.send_message(
        message.chat.id,
        "Привет! Я бот, подключенный к нейросети. Задайте мне любой вопрос!",
        reply_markup=create_keyboard()
    )


@bot.message_handler(commands=['help'])
def help_command(message):
    """Обработчик команды /help"""
    user_id = message.from_user.id
    logger.info(f"Пользователь {user_id} запросил помощь")

    bot.send_message(
        message.chat.id,
        "Напишите мне сообщение, и я обращусь к нейросети.\n"
        "Команды:\n"
        "/start - начать новый диалог (сбросить историю)\n"
        "/help - показать эту справку\n\n"
    )

# ==================== ОБРАБОТЧИК ТЕКСТОВЫХ СООБЩЕНИЙ ====================


@bot.message_handler(content_types=['text'])
def handle_message(message):
    """Обработчик всех текстовых сообщений"""
    user_id = message.from_user.id
    user_message = message.text

    logger.info(
        f"Получено сообщение от пользователя {user_id}: {user_message}")

    if user_id not in user_sessions:
        logger.info(f"Новый пользователь {user_id}!")
        reset_user_context(user_id)

    user_sessions[user_id].append({"role": "user", "content": user_message})
    bot.send_chat_action(message.chat.id, 'typing')

    logger.info(f"Обработка запроса пользователя {user_id}")
    bot_response = get_ai_response(user_sessions[user_id])
    bot_response = clean_response(bot_response)
    user_sessions[user_id].append(
        {"role": "assistant", "content": bot_response})

    logger.info(f"Отправка ответа пользователю {user_id}")
    bot.send_message(message.chat.id, bot_response)

    logger.info(
        f"Диалог user {user_id}: {len(user_sessions[user_id])} сообщений")

# ==================== ОБРАБОТКА ОШИБОК ====================


@bot.message_handler(func=lambda message: True)
def handle_other_messages(message):
    """Обработчик всех остальных типов сообщений"""
    user_id = message.from_user.id
    logger.warning(
        f"""Пользователь {user_id} отправил неподдерживаемый
          тип сообщения: {message.content_type}""")
    bot.send_message(message.chat.id, "Отправьте текстовое сообщение")

# ==================== ЗАПУСК БОТА ====================


if __name__ == '__main__':
    logger.info("Запуск телеграм бота с нейросетью...")
    print("Бот запущен!")

    try:
        bot.infinity_polling()
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
        print("\nБот остановлен")
    except Exception as e:
        logger.critical(f"Критическая ошибка при работе бота: {e}")
        print(f"Произошла критическая ошибка: {e}")
