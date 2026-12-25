# SPDX-License-Identifier: AGPL-3.0-only

"""Turns what a person says into text with a speech server of the organization.

It speaks OpenAI's `/audio/transcriptions`, which whisper.cpp, Speaches, LocalAI and vLLM offer too. Without such a
server the browser recognizes speech by itself, where it can. No recording and no text is kept or logged here.
"""

import asyncio
import io
import wave

from asgiref.sync import async_to_sync

from projectzero.ai import check, client, config
from projectzero.core import audit, hooks, secrets
from projectzero.core.errors import Conflict, Invalid

KEYS = {"address": "SPEECH_BASE_URL", "model": "SPEECH_MODEL", "key": "SPEECH_API_KEY"}
USUAL_MODEL = "whisper-1"
# Two minutes as the browser sends them take 4 MB, and the proxy lets 5 MB through.
MAX_BYTES = 5 * 1024 * 1024
SECONDS = 90

audit.register_action("ai.speech_changed", "instance", keys=("keys", KEYS["address"], KEYS["model"]))
hooks.register("speech_is_connected", lambda: secrets.is_set(KEYS["address"]))


def _stored():
    return {name: secrets.get_value(key) for name, key in KEYS.items()}


def shown():
    stored = _stored()
    return {"address": stored["address"], "model": stored["model"], "key_set": bool(stored["key"])}


def save(actor, address, model="", key="", confirm_public=False):
    """Tries the server first and keeps only one that works. Without an address, browsers do it by themselves again."""
    address = address.strip().rstrip("/")
    values = {"address": address, "model": model.strip() or USUAL_MODEL if address else ""}
    if address:
        stored = _stored()
        same = config.api_root(address) == config.api_root(stored["address"])
        check.refuse_public(address, confirm_public or same)
        try:
            _ask(values | {"key": key or (stored["key"] if same else "")}, _silence(), "en")
        except client.AiError as error:
            problem = "key_refused" if error.status in (401, 403) else "not_a_speech_server"
            problem = "nobody_listens" if error.code == "ai_unreachable" else problem
            details = {"host": check._host(address)}
            raise Invalid(problem, details, message_key=f"ai_settings.{problem}") from None
        if key:
            values["key"] = key
    secrets.set_values(actor, {KEYS[name]: value for name, value in values.items()}, action="ai.speech_changed")


def text_of(recording, language):
    """`recording` is a WAV file."""
    if not (recording[:4] == b"RIFF" and recording[8:12] == b"WAVE"):
        raise Invalid("not_a_recording", message_key="ai.not_a_recording")
    settings = _stored()
    if not settings["address"]:
        raise Conflict("speech_off", message_key="ai.speech_off")
    try:
        return _ask(settings, recording, language)
    except client.AiError as error:
        code = "speech_unreachable" if error.code == "ai_unreachable" else "speech_no_answer"
        raise Invalid(code, message_key=f"ai.{code}") from None


@async_to_sync
async def _ask(settings, recording, language):
    async with client.connect(config.api_root(settings["address"]), settings["key"]) as api:
        try:
            async with asyncio.timeout(SECONDS):
                answer = await api.audio.transcriptions.create(
                    file=("speech.wav", recording, "audio/wav"),
                    model=settings["model"],
                    language=language,
                    response_format="json",
                )
        except TimeoutError:
            raise client.AiError("ai_no_answer") from None
    text = getattr(answer, "text", None)
    if not isinstance(text, str):
        raise client.AiError("ai_no_answer")
    return " ".join(text.split())


def _silence():
    """A second of nothing, to find out whether a server takes recordings."""
    file = io.BytesIO()
    with wave.open(file, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(16000)
        sound.writeframes(bytes(32000))
    return file.getvalue()
