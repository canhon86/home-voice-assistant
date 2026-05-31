from __future__ import annotations

import os
from dataclasses import dataclass


try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(dotenv_path: str = ".env") -> None:
        env_path = dotenv_path
        if not os.path.exists(env_path):
            return
        with open(env_path, encoding="utf-8") as env_file:
            for line in env_file:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw in (None, ""):
        return default
    return int(raw)


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw in (None, ""):
        return default
    return float(raw)


def _get_optional_int(name: str) -> int | None:
    raw = os.getenv(name)
    if raw in (None, ""):
        return None
    return int(raw)


@dataclass(frozen=True)
class Settings:
    assistant_name: str
    language: str
    llm_provider: str
    chat_model: str
    ollama_base_url: str
    ollama_model: str
    ollama_timeout_seconds: float
    deepseek_api_key: str | None
    deepseek_base_url: str
    deepseek_model: str
    deepseek_timeout_seconds: float
    transcribe_model: str
    transcribe_prompt: str | None
    tts_model: str
    tts_voice: str
    tts_instructions: str | None
    sample_rate: int
    channels: int
    input_device: int | None
    output_device: int | None
    max_record_seconds: float
    silence_stop_seconds: float
    min_record_seconds: float
    voice_rms_threshold: float
    wake_mode: str
    openwakeword_model_path: str | None
    wake_threshold: float
    system_prompt: str


def load_settings() -> Settings:
    load_dotenv(".env")

    assistant_name = os.getenv("ASSISTANT_NAME", "小助手")
    language = os.getenv("ASSISTANT_LANGUAGE", "zh")

    default_prompt = (
        "你是一个家里使用的中文语音助手。回答要准确、自然、简洁。"
        "如果用户的问题需要实时信息但你无法确认，直接说明需要联网核实。"
        "不要编造事实；能给步骤时给清楚步骤。"
    )

    return Settings(
        assistant_name=assistant_name,
        language=language,
        llm_provider=os.getenv("LLM_PROVIDER", "ollama").strip().lower(),
        chat_model=os.getenv("OPENAI_CHAT_MODEL", "gpt-5.1-mini"),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/"),
        ollama_model=os.getenv("OLLAMA_MODEL", "qwen3:8b"),
        ollama_timeout_seconds=_get_float("OLLAMA_TIMEOUT_SECONDS", 120.0),
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY") or None,
        deepseek_base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/"),
        deepseek_model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        deepseek_timeout_seconds=_get_float("DEEPSEEK_TIMEOUT_SECONDS", 120.0),
        transcribe_model=os.getenv("OPENAI_TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe"),
        transcribe_prompt=os.getenv("OPENAI_TRANSCRIBE_PROMPT") or None,
        tts_model=os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"),
        tts_voice=os.getenv("OPENAI_TTS_VOICE", "alloy"),
        tts_instructions=os.getenv("OPENAI_TTS_INSTRUCTIONS") or None,
        sample_rate=_get_int("AUDIO_SAMPLE_RATE", 16000),
        channels=_get_int("AUDIO_CHANNELS", 1),
        input_device=_get_optional_int("INPUT_DEVICE"),
        output_device=_get_optional_int("OUTPUT_DEVICE"),
        max_record_seconds=_get_float("RECORD_MAX_SECONDS", 12.0),
        silence_stop_seconds=_get_float("SILENCE_STOP_SECONDS", 1.1),
        min_record_seconds=_get_float("MIN_RECORD_SECONDS", 0.6),
        voice_rms_threshold=_get_float("VOICE_RMS_THRESHOLD", 0.012),
        wake_mode=os.getenv("WAKE_MODE", "press-enter").strip().lower(),
        openwakeword_model_path=os.getenv("OPENWAKEWORD_MODEL_PATH") or None,
        wake_threshold=_get_float("WAKE_THRESHOLD", 0.55),
        system_prompt=os.getenv("ASSISTANT_SYSTEM_PROMPT", default_prompt),
    )
