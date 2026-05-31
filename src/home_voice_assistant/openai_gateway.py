from __future__ import annotations

import json
import tempfile
from pathlib import Path
from urllib import request

from .config import Settings


class AssistantGateway:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._openai_client: OpenAI | None = None

    def transcribe(self, wav_path: Path) -> str:
        kwargs = {}
        if self._settings.transcribe_prompt:
            kwargs["prompt"] = self._settings.transcribe_prompt

        with wav_path.open("rb") as audio_file:
            transcript = self._openai.audio.transcriptions.create(
                model=self._settings.transcribe_model,
                file=audio_file,
                response_format="json",
                **kwargs,
            )
        return _extract_transcript_text(transcript)

    def answer(self, user_text: str) -> str:
        return self.answer_messages([{"role": "user", "content": user_text}])

    def answer_messages(self, messages: list[dict[str, str]]) -> str:
        if self._settings.llm_provider == "ollama":
            return self._answer_with_ollama(messages)
        if self._settings.llm_provider == "deepseek":
            return self._answer_with_deepseek(messages)
        if self._settings.llm_provider == "openai":
            user_text = messages[-1]["content"] if messages else ""
            return self._answer_with_openai(user_text)
        raise ValueError(f"Unsupported LLM_PROVIDER={self._settings.llm_provider!r}")

    def synthesize_to_wav(self, text: str) -> Path:
        path = Path(tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name)
        kwargs = {}
        if self._settings.tts_instructions:
            kwargs["instructions"] = self._settings.tts_instructions

        with self._openai.audio.speech.with_streaming_response.create(
            model=self._settings.tts_model,
            voice=self._settings.tts_voice,
            input=text,
            response_format="wav",
            **kwargs,
        ) as response:
            response.stream_to_file(str(path))
        return path

    @property
    def _openai(self):
        if self._openai_client is None:
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise RuntimeError(
                    "当前操作需要 OpenAI SDK。请先运行 `pip install -e .` 安装依赖，"
                    "或者只使用 `LLM_PROVIDER=ollama` 的文本问答。"
                ) from exc
            self._openai_client = OpenAI()
        return self._openai_client

    def _answer_with_openai(self, user_text: str) -> str:
        response = self._openai.responses.create(
            model=self._settings.chat_model,
            instructions=self._settings.system_prompt,
            input=user_text,
        )
        text = getattr(response, "output_text", "")
        return text.strip() or "我刚才没有生成出可用回答。"

    def _answer_with_ollama(self, messages: list[dict[str, str]]) -> str:
        payload = {
            "model": self._settings.ollama_model,
            "stream": False,
            "options": {
                "temperature": 0.2,
            },
            "messages": [
                {"role": "system", "content": self._settings.system_prompt},
                *messages,
            ],
        }
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            f"{self._settings.ollama_base_url}/api/chat",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=self._settings.ollama_timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
        except OSError as exc:
            raise RuntimeError(
                "无法连接 Ollama。请确认 OLLAMA_BASE_URL 可访问，"
                "并且 Ollama 已启动且允许局域网访问。"
            ) from exc

        message = data.get("message") or {}
        text = str(message.get("content", "")).strip()
        return text or "我刚才没有生成出可用回答。"

    def _answer_with_deepseek(self, messages: list[dict[str, str]]) -> str:
        if not self._settings.deepseek_api_key:
            raise RuntimeError("缺少 DEEPSEEK_API_KEY，请先在 .env 中配置。")

        payload = {
            "model": self._settings.deepseek_model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": self._settings.system_prompt},
                *messages,
            ],
        }
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            f"{self._settings.deepseek_base_url}/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._settings.deepseek_api_key}",
            },
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=self._settings.deepseek_timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
        except OSError as exc:
            raise RuntimeError("无法连接 DeepSeek API，请确认网络、API key 和账户余额。") from exc

        choices = data.get("choices") or []
        if not choices:
            return "我刚才没有生成出可用回答。"
        message = choices[0].get("message") or {}
        text = str(message.get("content", "")).strip()
        return text or "我刚才没有生成出可用回答。"


OpenAIGateway = AssistantGateway


def _extract_transcript_text(transcript: object) -> str:
    if isinstance(transcript, str):
        return transcript.strip()
    if isinstance(transcript, dict):
        return str(transcript.get("text", "")).strip()
    return str(getattr(transcript, "text", "")).strip()
