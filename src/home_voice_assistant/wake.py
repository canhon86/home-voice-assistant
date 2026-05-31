from __future__ import annotations

import importlib

import numpy as np
import sounddevice as sd

from .config import Settings


class WakeListener:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def wait(self) -> None:
        if self._settings.wake_mode == "press-enter":
            input(f"按 Enter 后开始说话，或 Ctrl+C 退出：")
            return
        if self._settings.wake_mode == "openwakeword":
            self._wait_openwakeword()
            return
        raise ValueError(f"Unsupported WAKE_MODE={self._settings.wake_mode!r}")

    def _wait_openwakeword(self) -> None:
        openwakeword_model = importlib.import_module("openwakeword.model")
        model_paths = [self._settings.openwakeword_model_path] if self._settings.openwakeword_model_path else None
        model = openwakeword_model.Model(wakeword_models=model_paths)

        chunk_size = 1280
        print("正在等待唤醒词...")
        with sd.InputStream(
            samplerate=16000,
            channels=1,
            dtype="int16",
            device=self._settings.input_device,
            blocksize=chunk_size,
        ) as stream:
            while True:
                audio, _overflowed = stream.read(chunk_size)
                prediction = model.predict(audio.reshape(-1).astype(np.int16))
                if not prediction:
                    continue
                score = max(float(value) for value in prediction.values())
                if score >= self._settings.wake_threshold:
                    print(f"唤醒成功：{score:.2f}")
                    return
