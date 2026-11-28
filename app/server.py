"""Serve the dinner UI and run short recordings through the bundled model."""

import asyncio
import io
import logging
import math
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .planner import interpret, recipe_card
from .voice import speak

STATIC = Path(__file__).with_name("static")
MODEL_DIR = "/opt/whisper"
MAX_AUDIO_BYTES = 1_000_000
MAX_SECONDS = 18
MAX_SAMPLES = 16_000 * MAX_SECONDS
DINNER_WORDS = (
    "paneer, palak, aloo, chana, masoor dal, pyaaz, lehsun, "
    "gobhi, matar, besan, dahi, tamatar, jeera, chawal"
)
ALLOWED_AUDIO = {"audio/webm", "audio/ogg", "audio/mp4", "audio/wav", "audio/x-wav"}
LOG = logging.getLogger(__name__)


def start_model():
    from faster_whisper import WhisperModel

    model = WhisperModel(
        MODEL_DIR,
        device="cpu",
        compute_type="int8",
        cpu_threads=min(4, len(os.sched_getaffinity(0))) if hasattr(os, "sched_getaffinity") else 4,
        local_files_only=True,
    )
    return model


@asynccontextmanager
async def lifespan(app):
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="speech")
    app.state.executor = executor
    app.state.busy = False
    app.state.voice_busy = False
    app.state.model = None
    try:
        app.state.model = await asyncio.get_running_loop().run_in_executor(executor, start_model)
    except (ImportError, OSError, RuntimeError, ValueError):
        LOG.exception("The speech model could not load")
    try:
        logging.getLogger("uvicorn.error").info(
            "Open Thali Talk at http://localhost:3000 for microphone recording (default Compose port)."
        )
        yield
    finally:
        executor.shutdown(wait=True, cancel_futures=True)


app = FastAPI(title="Thali Talk", lifespan=lifespan, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class TextTurn(BaseModel):
    text: str = Field(min_length=1, max_length=420)


@app.get("/")
def home(request: Request):
    host, _, port = request.headers.get("host", "").partition(":")
    if request.url.scheme == "http" and host == "0.0.0.0" and (not port or port.isascii() and port.isdecimal()):
        # The bind address shown by Uvicorn is not a trustworthy browser origin.
        localhost = f"localhost:{port}" if port else "localhost"
        return RedirectResponse(request.url.replace(netloc=localhost), status_code=302)
    return FileResponse(STATIC / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


@app.get("/health")
def health():
    if app.state.model is None:
        raise HTTPException(503, "The speech model is unavailable.")
    return {"status": "ready"}


@app.post("/api/interpret")
def interpret_text(body: TextTurn):
    return interpret(body.text)


class SpokenReply(BaseModel):
    text: str = Field(min_length=1, max_length=1_250)


@app.post("/api/speak")
async def speak_reply(body: SpokenReply):
    if app.state.voice_busy:
        raise HTTPException(429, "The read-aloud voice is busy.")
    app.state.voice_busy = True
    try:
        audio = await run_in_threadpool(speak, body.text)
    except ValueError as error:
        raise HTTPException(400, "There is no text to read aloud.") from error
    except (ImportError, OSError, RuntimeError) as error:
        LOG.warning("Read-aloud voice failed (%s)", type(error).__name__)
        raise HTTPException(503, "Read-aloud voice is unavailable.") from error
    finally:
        app.state.voice_busy = False
    return Response(audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@app.get("/api/recipes/{recipe_id}")
def recipe(recipe_id: str, servings: int = 2):
    card = recipe_card(recipe_id, servings)
    if card is None:
        raise HTTPException(404, "That recipe or serving count is unavailable.")
    return card


class InvalidRecording(ValueError):
    pass


def decode_short_audio(recording):
    import av
    import numpy as np

    frames = []
    frame_count = 0
    resampler = av.AudioResampler(format="fltp", layout="mono", rate=16_000)
    try:
        with av.open(io.BytesIO(recording), mode="r") as clip:
            if not clip.streams.audio:
                raise InvalidRecording("The recording contains no audio.")
            for frame in clip.decode(audio=0):
                for output in resampler.resample(frame):
                    frame_count += output.samples
                    if frame_count > MAX_SAMPLES:
                        raise InvalidRecording("Keep the recording under 18 seconds.")
                    frames.append(output.to_ndarray().flatten())
            for output in resampler.resample(None):
                frame_count += output.samples
                if frame_count > MAX_SAMPLES:
                    raise InvalidRecording("Keep the recording under 18 seconds.")
                frames.append(output.to_ndarray().flatten())
    except (av.FFmpegError, EOFError) as exc:
        raise InvalidRecording("The recording could not be read. Please record again.") from exc

    if frame_count < 4_000:
        raise InvalidRecording("That recording was too short. Please speak and try again.")
    return np.concatenate(frames)


def transcribe(model, recording, choosing, language="en"):
    audio = decode_short_audio(recording)
    hotwords = DINNER_WORDS if language == "en" and not choosing and len(audio) >= 28_800 else None
    segments, _ = model.transcribe(
        audio, language=language, beam_size=2, temperature=0, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
        condition_on_previous_text=False, max_new_tokens=90,
        hotwords=hotwords,
    )
    parts = [
        segment.text.strip()
        for segment in segments
        if math.isfinite(segment.avg_logprob) and segment.avg_logprob >= -1.15
    ]
    return " ".join(parts)[:420]


@app.post("/api/transcribe")
async def transcribe_audio(request: Request, choosing: bool = False, language: Literal["en", "hi"] = "en"):
    model = app.state.model
    if model is None:
        raise HTTPException(503, "Voice is unavailable. You can still type a dinner request.")
    media_type = request.headers.get("content-type", "").split(";", 1)[0].lower()
    if media_type not in ALLOWED_AUDIO:
        raise HTTPException(415, "This audio format is unsupported.")

    recording = bytearray()
    async for chunk in request.stream():
        if len(recording) + len(chunk) > MAX_AUDIO_BYTES:
            raise HTTPException(413, "That recording is too large. Try a shorter request.")
        recording.extend(chunk)
    if not recording:
        raise HTTPException(422, "Nothing was recorded. Try speaking again.")
    if app.state.busy:
        raise HTTPException(429, "The microphone service is busy. Try again in a moment.")

    app.state.busy = True
    task = asyncio.get_running_loop().run_in_executor(
        app.state.executor, transcribe, model, bytes(recording), choosing, language
    )

    def release(future):
        app.state.busy = False
        # Retrieve any error even if the request disconnected or timed out.
        if not future.cancelled():
            future.exception()

    task.add_done_callback(release)
    try:
        transcript = await asyncio.wait_for(asyncio.shield(task), timeout=25)
    except InvalidRecording as error:
        raise HTTPException(422, str(error)) from error
    except TimeoutError as error:
        raise HTTPException(504, "Voice took too long. Try a shorter recording.") from error
    except Exception as error:
        LOG.warning("Speech processing failed (%s)", type(error).__name__)
        raise HTTPException(500, "Voice could not be processed. Please retry.") from error
    if not transcript:
        raise HTTPException(422, "I did not catch any speech. Move closer to the mic and try again.")
    return {"text": transcript, "turn": interpret(transcript)}
