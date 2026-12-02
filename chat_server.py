"""AI-чат: FastAPI + WebSocket + DeepSeek V4.1 Flash (Python 3.15)."""
import asyncio
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-flash")
SYSTEM_PROMPT = os.environ.get(
    "SYSTEM_PROMPT", "Ты дружелюбный ассистент. Отвечай кратко и по делу."
)
MAX_HISTORY = 20  # сколько последних сообщений помнить в рамках одного чата
INDEX = Path(__file__).with_name("index.html")

app = FastAPI(title="AI Chat")


def stream_completion(messages: list[dict], on_chunk) -> None:
    """Синхронный потоковый запрос к OpenAI-совместимому API (только stdlib)."""
    body = json.dumps({"model": MODEL, "messages": messages, "stream": True}).encode()
    req = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
            "Accept": "text/event-stream",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        for raw in resp:  # ответ приходит построчно в формате SSE
            line = raw.decode("utf-8").strip()
            if not line.startswith("data:"):
                continue
            data = line.removeprefix("data:").strip()
            if data == "[DONE]":
                break
            choices = json.loads(data).get("choices") or [{}]
            text = choices[0].get("delta", {}).get("content")
            if text:
                on_chunk(text)


async def ask_ai(ws: WebSocket, history: list[dict]) -> str:
    """Запускает запрос в отдельном потоке и пересылает куски ответа в сокет."""
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[str | None] = asyncio.Queue()

    def on_chunk(text: str) -> None:
        loop.call_soon_threadsafe(queue.put_nowait, text)

    messages = [{"role": "system", "content": SYSTEM_PROMPT}, *history]
    task = asyncio.create_task(asyncio.to_thread(stream_completion, messages, on_chunk))
    task.add_done_callback(lambda _: loop.call_soon_threadsafe(queue.put_nowait, None))
    answer = []
    while (chunk := await queue.get()) is not None:
        answer.append(chunk)
        await ws.send_json({"type": "chunk", "text": chunk})
    await task  # пробрасывает исключение из потока, если оно было
    return "".join(answer)


def describe_error(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        detail = exc.read().decode("utf-8", "replace")[:300]
        return f"Ошибка API {exc.code}: {detail}"
    if isinstance(exc, urllib.error.URLError):
        return f"Нет связи с API: {exc.reason}"
    return f"Ошибка: {exc}"


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return INDEX.read_text(encoding="utf-8")


@app.websocket("/ws")
async def chat(ws: WebSocket) -> None:
    await ws.accept()
    history: list[dict] = []
    try:
        while True:
            text = (await ws.receive_text()).strip()
            if not text:
                continue
            if not API_KEY:
                await ws.send_json({"type": "error", "text": "Не задан DEEPSEEK_API_KEY"})
                continue
            history.append({"role": "user", "content": text})
            try:
                answer = await ask_ai(ws, history[-MAX_HISTORY:])
            except Exception as exc:  # сообщаем клиенту и продолжаем работу
                history.pop()
                await ws.send_json({"type": "error", "text": describe_error(exc)})
                continue
            history.append({"role": "assistant", "content": answer})
            await ws.send_json({"type": "end"})
    except WebSocketDisconnect:
        pass


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8000)))
