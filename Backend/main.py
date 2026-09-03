import asyncio
import json

from fastapi import (
    Depends,
    FastAPI,
    File,
    HTTPException,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from starlette.websockets import WebSocketState

from config import (
    ALLOWED_AUDIO_CONTENT_TYPES,
    APP_API_KEY,
    CHAT_RATE_LIMIT_PER_MIN,
    CORS_ALLOW_CREDENTIALS,
    CORS_ALLOW_ORIGINS,
    MAX_AUDIO_BYTES,
    MAX_WS_CONNECTIONS_PER_IP,
    OPENAI_API_KEY,
    RAG_MIN_SIMILARITY,
    STT_RATE_LIMIT_PER_MIN,
    STT_TIMEOUT_SECONDS,
)
from llm.prompt import SYSTEM_PROMPT
from llm.stream import stream_response
from rag.retrieve import retrieve_context, get_rag_status
from security import (
    ConnectionLimiter,
    SlidingWindowRateLimiter,
    get_client_ip_from_request,
    get_client_ip_from_ws,
    require_http_api_key,
    validate_ws_api_key,
)
from soc import SOC_ACTION_MODULES, classify_intent

app = FastAPI(title="AI Security Operations Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOW_ORIGINS,
    allow_credentials=CORS_ALLOW_CREDENTIALS,
    allow_methods=["*"],
    allow_headers=["*"],
)

stt_rate_limiter = SlidingWindowRateLimiter(max_requests=STT_RATE_LIMIT_PER_MIN)
chat_rate_limiter = SlidingWindowRateLimiter(max_requests=CHAT_RATE_LIMIT_PER_MIN)
ws_connection_limiter = ConnectionLimiter(max_connections_per_key=MAX_WS_CONNECTIONS_PER_IP)
try:
    import multipart  # type: ignore # noqa: F401
    MULTIPART_INSTALLED = True
except Exception:
    MULTIPART_INSTALLED = False


@app.get("/")
def health():
    return {"status": "ok", "service": "ai-security-operations-assistant"}


@app.get("/ready")
def ready():
    rag_status = get_rag_status()
    checks = {
        "openai_api_key_configured": bool(OPENAI_API_KEY),
        "app_api_key_configured": bool(APP_API_KEY),
        "python_multipart_installed": MULTIPART_INSTALLED,
        "rag_assets_exist": bool(rag_status["assets_exist"]),
        "rag_min_similarity": RAG_MIN_SIMILARITY,
    }
    all_ok = (
        checks["openai_api_key_configured"]
        and checks["app_api_key_configured"]
        and checks["python_multipart_installed"]
        and checks["rag_assets_exist"]
    )
    status_code = "ready" if all_ok else "not_ready"
    return {"status": status_code, "checks": checks, "rag": rag_status}


@app.get("/modules")
def action_modules():
    return {
        "modules": [
            {
                "name": module.name,
                "label": module.label,
                "description": module.description,
                "examples": module.examples,
            }
            for module in SOC_ACTION_MODULES
        ]
    }


@app.get("/classify")
def classify_query(q: str):
    if not q.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query parameter `q` is required.",
        )
    return classify_intent(q)


async def read_upload_limited(file: UploadFile, max_bytes: int) -> bytes:
    payload = bytearray()
    size = 0

    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        size += len(chunk)
        if size > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Audio file too large. Max {max_bytes} bytes.",
            )
        payload.extend(chunk)

    return bytes(payload)


if MULTIPART_INSTALLED:
    @app.post("/stt")
    async def speech_to_text(
        request: Request,
        file: UploadFile = File(...),
        _: str = Depends(require_http_api_key),
    ):
        """
        Receives audio from frontend mic,
        converts it to text using Whisper,
        returns plain text.
        """
        client_ip = get_client_ip_from_request(request)
        if not stt_rate_limiter.allow(client_ip):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded for /stt",
            )

        if file.content_type not in ALLOWED_AUDIO_CONTENT_TYPES:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"Unsupported audio content type: {file.content_type}",
            )

        audio_bytes = await read_upload_limited(file, MAX_AUDIO_BYTES)

        try:
            text = await asyncio.wait_for(
                run_in_threadpool(_transcribe_audio, audio_bytes),
                timeout=STT_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError as exc:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Speech transcription timed out",
            ) from exc

        return {"text": text}
else:
    @app.post("/stt")
    async def speech_to_text_unavailable(_: str = Depends(require_http_api_key)):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="STT unavailable: python-multipart is not installed.",
        )


@app.websocket("/chat")
async def chat(ws: WebSocket):
    """
    WebSocket endpoint:
    - accepts text input
    - retrieves RAG context
    - streams text tokens
    - sends final voice response
    """
    client_ip = get_client_ip_from_ws(ws)
    if not validate_ws_api_key(ws):
        await ws.close(code=1008, reason="Unauthorized")
        return
    if not ws_connection_limiter.try_acquire(client_ip):
        await ws.close(code=1013, reason="Too many connections")
        return

    await ws.accept()
    print("WebSocket connected")

    send_lock = asyncio.Lock()
    response_task: asyncio.Task | None = None

    async def safe_send_json(payload: dict):
        if ws.client_state != WebSocketState.CONNECTED:
            return
        async with send_lock:
            if ws.client_state == WebSocketState.CONNECTED:
                await ws.send_json(payload)

    async def safe_send_bytes(payload: bytes):
        if ws.client_state != WebSocketState.CONNECTED:
            return
        async with send_lock:
            if ws.client_state == WebSocketState.CONNECTED:
                await ws.send_bytes(payload)

    async def cancel_response(send_interrupt: bool):
        nonlocal response_task
        if response_task and not response_task.done():
            response_task.cancel()
            try:
                await response_task
            except asyncio.CancelledError:
                pass
        response_task = None
        if send_interrupt:
            await safe_send_json({"type": "interrupted"})

    async def handle_message(user_text: str):
        try:
            intent = classify_intent(user_text)
            context_docs = await run_in_threadpool(
                retrieve_context,
                user_text,
                3,
                RAG_MIN_SIMILARITY,
            )

            if not context_docs:
                await safe_send_json(
                    {
                        "type": "assistant",
                        "value": (
                            f"Routed to {intent['label']}, but I do not have enough "
                            "SOC project context to answer that safely."
                        ),
                    }
                )
                return

            context_docs = [
                (
                    "SOC intent routing metadata:\n"
                    f"- Module: {intent['label']}\n"
                    f"- Intent: {intent['intent']}\n"
                    f"- Confidence: {intent['confidence']:.2f}"
                ),
                *context_docs,
            ]

            full_answer: list[str] = []
            async for token in stream_response(SYSTEM_PROMPT, context_docs, user_text):
                full_answer.append(token)
                await safe_send_json({"type": "token", "value": token})

            final_answer = "".join(full_answer)
            await safe_send_json({"type": "done"})

            try:
                audio_bytes = await run_in_threadpool(_text_to_speech, final_answer)
                await safe_send_bytes(audio_bytes)
            except Exception as tts_error:
                print("TTS error:", repr(tts_error))
        except asyncio.CancelledError:
            raise
        except Exception as err:
            print("Response task failed:", repr(err))
            await safe_send_json(
                {
                    "type": "error",
                    "value": "The assistant ran into an error while generating a response.",
                }
            )

    try:
        while True:
            raw = await ws.receive_text()

            if raw == "__interrupt__":
                await cancel_response(send_interrupt=True)
                continue

            try:
                payload = json.loads(raw)
                user_text = payload.get("text", "").strip()
            except json.JSONDecodeError:
                user_text = raw.strip()

            if not user_text:
                continue

            if not chat_rate_limiter.allow(client_ip):
                await safe_send_json(
                    {
                        "type": "error",
                        "value": "Rate limit exceeded for /chat messages.",
                    }
                )
                continue

            await cancel_response(send_interrupt=False)
            response_task = asyncio.create_task(handle_message(user_text))
    except WebSocketDisconnect:
        print("WebSocket disconnected")
    except Exception as err:
        print("WebSocket error:", repr(err))
    finally:
        await cancel_response(send_interrupt=False)
        ws_connection_limiter.release(client_ip)
        print("WebSocket closed")


def _transcribe_audio(audio_bytes: bytes) -> str:
    from audio.speech_text import transcribe_audio

    return transcribe_audio(audio_bytes)


def _text_to_speech(text: str) -> bytes:
    from audio.text_speech import text_to_speech

    return text_to_speech(text)
