import os
import tempfile
import unittest
from unittest.mock import patch

from home_voice_assistant.config import load_settings
from home_voice_assistant.openai_gateway import _extract_transcript_text


class ConfigTests(unittest.TestCase):
    def test_load_settings_defaults(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            old_cwd = os.getcwd()
            with patch.dict(os.environ, {}, clear=True):
                os.chdir(tmpdir)
                try:
                    settings = load_settings()
                finally:
                    os.chdir(old_cwd)

        self.assertEqual(settings.llm_provider, "ollama")
        self.assertEqual(settings.ollama_model, "qwen3:8b")
        self.assertEqual(settings.ollama_base_url, "http://127.0.0.1:11434")
        self.assertEqual(settings.deepseek_model, "deepseek-chat")
        self.assertEqual(settings.deepseek_base_url, "https://api.deepseek.com")
        self.assertEqual(settings.chat_model, "gpt-5.1-mini")
        self.assertEqual(settings.wake_mode, "press-enter")
        self.assertEqual(settings.sample_rate, 16000)

    def test_extract_transcript_text(self):
        self.assertEqual(_extract_transcript_text({"text": "  你好  "}), "你好")


if __name__ == "__main__":
    unittest.main()
