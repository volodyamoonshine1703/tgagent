# AiTunnel Personal Agent — Obsidian-first

Личный Telegram-агент для MacBook Air M2. Telegram является UI, AiTunnel — LLM gateway/router, Obsidian — долговременное хранилище знаний и личных данных, SQLite — только небольшой operational cache/state слой.

## Что изменилось по сравнению с первым MVP

- **AiTunnel API key не хранится в `.env`, SQLite или Obsidian.** Пользователь отправляет его после `/start`; бот валидирует `/v1/models`, удаляет Telegram-сообщение с ключом и сохраняет credential через `keyring` (на macOS — Keychain). Python `keyring` официально поддерживает macOS Keychain.
- **Private mode включён по умолчанию.** В `ALLOWED_USERS` указывается Telegram numeric user id. Для личного бота не оставляйте пустой whitelist.
- **Obsidian-first storage.** Tasks, notes и health journal пишутся через Local REST API plugin. Произвольный доступ LLM к файлам не выдаётся: есть узкие tools `create_task`, `create_note`, `log_health`, `search_vault`.
- SQLite оставлен только для Telegram/session/request/model-cache state. Это позволяет не превращать vault в реляционную БД.

## Obsidian setup

Установите и включите актуальный Local REST API plugin. Он предоставляет Bearer-authenticated `/vault/*` CRUD, `/search/simple/`, `/search/` и MCP. По умолчанию HTTPS endpoint — `https://127.0.0.1:27124` и сертификат self-signed; для локального клиента `OBSIDIAN_VERIFY_TLS=false` допустим. См. официальную документацию plugin.

## Install

```bash
python3.10 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# заполнить TELEGRAM_BOT_TOKEN, ALLOWED_USERS, OBSIDIAN_API_KEY
python -m app
```

## Первый запуск

1. Добавьте свой Telegram numeric ID в `ALLOWED_USERS`.
2. Запустите бота и `/start`.
3. Пришлите AiTunnel API key одним сообщением.
4. Бот проверит ключ, удалит сообщение и сохранит credential в системном Keychain.
5. `/models` обновит список моделей и цены из вашего `/v1/models`.
6. `/task`, `/note`, `/health`, `/vault` работают через Obsidian.

## Безопасность

- Не кладите AiTunnel key в `.env`.
- Не логируйте credential.
- Не давайте LLM raw filesystem tool.
- Для публичного режима каждый Telegram user должен подключать **свой** AiTunnel key.
- `/revoke_key` удаляет локальный credential.
- Obsidian Local REST API должен оставаться bound to localhost; не пробрасывайте его наружу без дополнительной аутентификации/VPN.

## Команды

`/start`, `/help`, `/clear`, `/stats`, `/models`, `/route <text>`, `/presets`, `/settings`, `/revoke_key`, `/task <text>`, `/note <title>`, `/health <text>`, `/vault <query>`.

## Личные данные и health

Структура vault рекомендуется такой:

```text
Tasks/
Notes/
Health/daily/
Projects/
Calendar/
Conversations/
```

Health записи хранятся как обычный Markdown с frontmatter. Агент может вести журнал и сводки, но медицинские решения не следует автоматизировать без проверки специалистом.

## Проверка

В проекте есть smoke/unit tests для SQLite и core routing. Полный запуск Telegram/AiTunnel/Obsidian требует реальных credentials и внешней сети.

## Agent layer

Обычный текстовый запрос проходит через agent loop. Модель может вызывать только whitelisted tools: `create_task`, `create_note`, `log_health`, `search_vault`. Произвольного доступа к файлам или shell у модели нет.

## Office/PDF

Бот принимает `.pdf`, `.docx`, `.xlsx`, `.pptx`, `.txt`, `.md`, `.csv`, `.json`. Office-файлы разбираются локально из OOXML без LibreOffice/тяжёлых серверов. PDF извлекается через `pypdf`; для PDF без извлекаемого текста можно использовать нативную PDF-передачу AITUNNEL через `type=file` + base64.

## AITUNNEL prompt caching

В проекте больше нет искусственного лимита `CONTEXT_MESSAGE_LIMIT` или собственного TTL/очереди кэша. История чата хранится целиком в SQLite. При каждом запросе используется стабильный `session_id` для AITUNNEL sticky routing. Для Claude/AITUNNEL-совместимого Anthropic caching по умолчанию передаётся `cache_control: {"type":"ephemeral"}`; режим `anthropic_1h` можно включить, если нужен TTL 1 час. Для OpenAI/DeepSeek/Gemini и других моделей, где кэширование неявное, параметр не навязывается - AITUNNEL сам применяет provider-specific caching.

Это не означает бесконечный контекст модели: у каждой модели есть собственное максимальное context length, а AITUNNEL автоматически оптимизирует сообщения при его превышении. Общего лимита количества запросов AITUNNEL нет, но остаются ограничения конкретного провайдера. См. официальную документацию AITUNNEL.


## Obsidian + расписание

Проект использует Obsidian Local REST API как долговременное хранилище. Поиск выполняется сервером Obsidian через `/search/simple/` или `/search/`, поэтому приложение не перечисляет весь vault для обычного запроса. Local REST API поддерживает CRUD, точечный PATCH по heading/frontmatter и структурированный JsonLogic search. See official plugin docs: https://github.com/coddingtonbear/obsidian-local-rest-api

Команды:

- `/task <текст>` — задача в `Tasks/`.
- `/taskat YYYY-MM-DD HH:MM <текст>` — задача + запись в `Calendar/YYYY-MM-DD.md` + Telegram reminder.
- `/schedule YYYY-MM-DD HH:MM <название>` — событие в расписании + reminder.
- `/remind 10m <текст>` / `/remind 2h <текст>` / `/remind 1d <текст>` — разовое напоминание.
- `/upcoming` — ближайшие неотправленные reminders.

При создании заметок агент выполняет серверный поиск похожего контента и добавляет Obsidian `[[wikilinks]]`. В результате связи автоматически становятся видимыми в Graph View Obsidian; отдельная графовая БД не требуется.

SQLite используется только для оперативного состояния и надёжной очереди Telegram reminders. Каноническое содержание задач, заметок, здоровья и календаря хранится в Obsidian.
