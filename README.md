# Paykassma Table Monitor Bot

Telegram-бот, который отслеживает появление новых строк в таблице на pro.paykassma.com и присылает уведомления.

## Установка

### 1. Установите Python 3.11+

Скачайте с https://python.org

### 2. Установите зависимости

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. Создайте .env файл

Скопируйте `.env.example` в `.env` и заполните:

```bash
copy .env.example .env
```

Отредактируйте `.env`:

```
TELEGRAM_BOT_TOKEN=   # Получить у @BotFather в Telegram
TELEGRAM_CHAT_ID=     # Получить у @userinfobot в Telegram
PAYKASSMA_LOGIN=      # Ваш email для входа на paykassma
PAYKASSMA_PASSWORD=   # Ваш пароль
TABLE_URL=            # Ссылка на страницу с таблицей
CHECK_INTERVAL=60     # Интервал проверки в секундах
```

#### Как получить Bot Token:
1. Напишите [@BotFather](https://t.me/BotFather) в Telegram
2. Отправьте `/newbot`
3. Следуйте инструкциям, скопируйте токен

#### Как получить Chat ID:
1. Напишите [@userinfobot](https://t.me/userinfobot) в Telegram
2. Он пришлёт ваш ID

### 4. Запустите бота

```bash
python bot.py
```

## Первый запуск

При первом запуске откроется окно браузера Chromium.

1. Бот попробует автоматически заполнить логин и пароль
2. **Вам нужно вручную ввести код 2FA**
3. После успешного входа переключитесь в терминал и **нажмите ENTER**
4. Бот сохранит сессию в файл `session_cookies.json`

При последующих запусках браузер будет открываться только если сессия истекла.

## Команды в Telegram

| Команда | Описание |
|---------|----------|
| `/start` | Информация о боте |
| `/status` | Статус сессии и количество отслеживаемых строк |
| `/check` | Немедленная проверка таблицы |

## Файлы

| Файл | Описание |
|------|----------|
| `session_cookies.json` | Сохранённые cookies сессии |
| `seen_rows.json` | Уже отправленные строки (чтобы не дублировать) |
| `bot.log` | Лог работы бота |

## Важно

- `session_cookies.json` и `.env` содержат чувствительные данные — **не публикуйте их**
- Если сессия истекает, бот уведомит вас в Telegram и при следующем запуске снова откроет браузер
