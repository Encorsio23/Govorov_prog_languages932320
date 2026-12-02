# AI-чат на FastAPI + WebSocket

Веб-приложение, в котором пользователь переписывается с моделью **DeepSeek V4.1 Flash**.
Ответ модели приходит потоком (по кусочкам) через WebSocket и сразу отображается в чате.

![Демонстрация работы](demo.gif)

## Состав

| Файл | Описание |
|------|----------|
| `chat_server.py` | Бэкенд: FastAPI, Python 3.15. `GET /` отдаёт страницу чата, `WS /ws` принимает сообщения и стримит ответ AI. |
| `index.html` | Фронтенд: чистый JavaScript без фреймворков. |
| `demo.gif` | Запись работы приложения. |

Ограничения задания соблюдены: `chat_server.py` не длиннее 150 строк, `index.html` не длиннее 50 строк,
из сторонних библиотек используется только `fastapi[standard]`. Запрос к API DeepSeek выполняется
стандартным модулем `urllib`.

## Как это работает

1. Браузер открывает `http://127.0.0.1:8000/` и получает `index.html`.
2. Страница подключается к `ws://127.0.0.1:8000/ws`.
3. Каждое сообщение пользователя уходит на сервер текстом. Сервер добавляет его в историю диалога
   (последние 20 сообщений) и отправляет запрос в DeepSeek с `stream: true`.
4. Куски ответа пересылаются в сокет как `{"type": "chunk", "text": "..."}`, в конце приходит
   `{"type": "end"}`, при ошибке `{"type": "error", "text": "..."}`.

## Запуск

Нужен Python 3.15 и API-ключ DeepSeek (https://platform.deepseek.com/api_keys).

```bash
python3.15 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install "fastapi[standard]"

export DEEPSEEK_API_KEY="sk-..."     # Windows PowerShell: $env:DEEPSEEK_API_KEY="sk-..."
python chat_server.py                # или: fastapi run chat_server.py
```

Затем откройте http://127.0.0.1:8000/ в браузере.

Ключ читается только из переменной окружения и в коде не хранится.

## Переменные окружения

| Переменная | По умолчанию | Назначение |
|------------|--------------|------------|
| `DEEPSEEK_API_KEY` | (обязательна) | Ключ API |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | Адрес OpenAI-совместимого API |
| `DEEPSEEK_MODEL` | `deepseek-flash` | Имя модели (`deepseek-flash` это DeepSeek V4.1 Flash) |
| `SYSTEM_PROMPT` | короткая инструкция ассистенту | Системный промпт |
| `HOST`, `PORT` | `127.0.0.1`, `8000` | Адрес сервера |

### Через агрегатор OpenRouter

```bash
export DEEPSEEK_API_KEY="sk-or-..."
export DEEPSEEK_BASE_URL="https://openrouter.ai/api/v1"
export DEEPSEEK_MODEL="deepseek/deepseek-v4.1-flash"
python chat_server.py
```
