from __future__ import annotations

import argparse
from pathlib import Path

from .config import load_settings
from .openai_gateway import AssistantGateway


def run_once() -> None:
    from .audio_io import AudioIO
    from .wake import WakeListener

    settings = load_settings()
    audio = AudioIO(settings)
    wake = WakeListener(settings)
    gateway = AssistantGateway(settings)

    wake.wait()
    audio.beep()
    question_audio = audio.record_until_silence()
    print(f"录音文件：{question_audio}")

    question = gateway.transcribe(question_audio)
    if not question:
        print("没有识别到内容。")
        return
    print(f"你说：{question}")

    answer = gateway.answer(question)
    print(f"{settings.assistant_name}：{answer}")

    speech = gateway.synthesize_to_wav(answer)
    audio.play_wav(speech)


def run_loop() -> None:
    while True:
        run_once()


def ask_text(text: str) -> None:
    settings = load_settings()
    answer = AssistantGateway(settings).answer(text)
    print(answer)


def transcribe_file(path: Path) -> None:
    settings = load_settings()
    print(AssistantGateway(settings).transcribe(path))


def main() -> None:
    parser = argparse.ArgumentParser(description="Local home voice assistant")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("once", help="wait for wake trigger, answer one spoken question")
    subparsers.add_parser("loop", help="keep answering spoken questions")
    subparsers.add_parser("devices", help="list audio input/output devices")
    serve_parser = subparsers.add_parser("serve", help="start browser microphone web client")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8787)

    ask_parser = subparsers.add_parser("ask", help="ask a text question without microphone")
    ask_parser.add_argument("text")

    transcribe_parser = subparsers.add_parser("transcribe", help="transcribe an existing WAV/MP3 file")
    transcribe_parser.add_argument("path", type=Path)

    args = parser.parse_args()

    if args.command == "devices":
        from .audio_io import list_audio_devices

        print(list_audio_devices())
    elif args.command == "ask":
        ask_text(args.text)
    elif args.command == "transcribe":
        transcribe_file(args.path)
    elif args.command == "loop":
        run_loop()
    elif args.command == "serve":
        from .web import serve

        serve(args.host, args.port)
    else:
        run_once()


if __name__ == "__main__":
    main()
