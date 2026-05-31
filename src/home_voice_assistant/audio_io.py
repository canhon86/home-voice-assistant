from __future__ import annotations

import tempfile
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf

from .config import Settings


def list_audio_devices() -> str:
    return str(sd.query_devices())


def _rms(samples: np.ndarray) -> float:
    if samples.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(samples.astype(np.float32)))))


class AudioIO:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def record_until_silence(self) -> Path:
        frames: list[np.ndarray] = []
        block_duration = 0.1
        block_size = int(self._settings.sample_rate * block_duration)
        max_blocks = int(self._settings.max_record_seconds / block_duration)
        silence_blocks_needed = max(1, int(self._settings.silence_stop_seconds / block_duration))
        min_blocks = max(1, int(self._settings.min_record_seconds / block_duration))

        print("开始听你说话...")
        silent_blocks = 0

        with sd.InputStream(
            samplerate=self._settings.sample_rate,
            channels=self._settings.channels,
            dtype="float32",
            device=self._settings.input_device,
            blocksize=block_size,
        ) as stream:
            for index in range(max_blocks):
                block, _overflowed = stream.read(block_size)
                mono = block[:, 0] if block.ndim == 2 else block
                frames.append(mono.copy())

                level = _rms(mono)
                threshold = self._settings.voice_rms_threshold
                if index >= min_blocks and level < threshold:
                    silent_blocks += 1
                else:
                    silent_blocks = 0

                if index >= min_blocks and silent_blocks >= silence_blocks_needed:
                    break

        samples = np.concatenate(frames) if frames else np.array([], dtype=np.float32)
        path = Path(tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name)
        sf.write(path, samples, self._settings.sample_rate)
        return path

    def play_wav(self, wav_path: Path) -> None:
        data, sample_rate = sf.read(wav_path, dtype="float32")
        sd.play(data, sample_rate, device=self._settings.output_device)
        sd.wait()

    def beep(self, frequency: int = 880, seconds: float = 0.12) -> None:
        sample_rate = self._settings.sample_rate
        t = np.linspace(0, seconds, int(sample_rate * seconds), endpoint=False)
        tone = (0.2 * np.sin(2 * np.pi * frequency * t)).astype(np.float32)
        sd.play(tone, sample_rate, device=self._settings.output_device)
        sd.wait()
        time.sleep(0.05)
