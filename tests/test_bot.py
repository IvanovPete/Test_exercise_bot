import requests
from unittest.mock import patch, MagicMock
import bot

# ==================== ТЕСТЫ ВСПОМОГАТЕЛЬНЫХ ФУНКЦИЙ ====================


def test_reset_user_context():
    user_id = 123
    bot.reset_user_context(user_id)
    assert user_id in bot.user_sessions
    user_session = bot.user_sessions[user_id][0]
    assert user_session["role"] == "system"
    assert "Отвечай на русском языке" in user_session["content"]


def test_clean_response_removes_symbols():
    text = "##Привет**"
    cleaned = bot.clean_response(text)
    assert "#" not in cleaned
    assert "*" not in cleaned
    assert cleaned == "Привет"


def test_create_keyboard():
    kb = bot.create_keyboard()
    buttons = [btn['text'] for row in kb.keyboard for btn in row]
    assert "/start" in buttons
    assert "/help" in buttons

# ==================== ТЕСТЫ API ВЗАИМОДЕЙСТВИЯ ====================


@patch("bot.requests.post")
def test_get_ai_response_success(mock_post):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [{"message": {"content": "Привет, мир!"}}]
    }
    mock_post.return_value = mock_response

    messages = [{"role": "user", "content": "Привет"}]
    result = bot.get_ai_response(messages)
    assert result == "Привет, мир!"


@patch("bot.requests.post")
def test_get_ai_response_error_429(mock_post):
    mock_response = MagicMock()
    mock_response.status_code = 429
    mock_response.text = "Too Many Requests"
    mock_post.return_value = mock_response

    result = bot.get_ai_response([{"role": "user", "content": "Привет"}])
    assert result == "Превышен лимит запросов."


@patch("bot.requests.post", side_effect=requests.exceptions.Timeout)
def test_get_ai_response_timeout(mock_post):
    result = bot.get_ai_response([{"role": "user", "content": "Привет"}])
    assert "Таймаут" in result


@patch("bot.requests.post", side_effect=requests.exceptions.ConnectionError)
def test_get_ai_response_connection_error(mock_post):
    result = bot.get_ai_response([{"role": "user", "content": "Привет"}])
    assert "Ошибка подключения" in result

# ==================== ТЕСТЫ ОБРАБОТЧИКОВ ====================


def test_start_command(monkeypatch):
    """Проверяем, что сбрасывается контекст и отправляется сообщение"""
    mock_send = MagicMock()
    monkeypatch.setattr(bot.bot, "send_message", mock_send)

    message = MagicMock()
    message.chat.id = 1
    message.from_user.id = 123

    bot.start_command(message)

    assert 123 in bot.user_sessions
    mock_send.assert_called_once()
    args, kwargs = mock_send.call_args
    assert "Привет!" in args[1]


def test_help_command(monkeypatch):
    mock_send = MagicMock()
    monkeypatch.setattr(bot.bot, "send_message", mock_send)

    message = MagicMock()
    message.chat.id = 1
    message.from_user.id = 123

    bot.help_command(message)

    mock_send.assert_called_once()
    args, kwargs = mock_send.call_args
    assert "/start" in args[1]
    assert "/help" in args[1]
