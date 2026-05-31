from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .config import load_settings
from .openai_gateway import AssistantGateway


INDEX_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Home Voice Assistant</title>
  <style>
    :root { color-scheme: light dark; font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
    body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: #101418; color: #f4f7fb; }
    main { width: min(760px, calc(100vw - 32px)); }
    h1 { font-size: 28px; margin: 0 0 18px; font-weight: 720; }
    .panel { background: #171d23; border: 1px solid #2b3440; border-radius: 8px; padding: 18px; }
    .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
    button { border: 0; border-radius: 7px; padding: 12px 16px; font-size: 16px; cursor: pointer; background: #2d7ff9; color: white; }
    button.secondary { background: #303943; }
    button.listening { background: #d06b1f; }
    button:disabled { opacity: .55; cursor: not-allowed; }
    textarea { width: 100%; box-sizing: border-box; margin: 14px 0 10px; min-height: 96px; resize: vertical; border-radius: 7px; border: 1px solid #384554; background: #0f1419; color: #f4f7fb; padding: 12px; font-size: 16px; line-height: 1.5; }
    .answer { min-height: 120px; white-space: pre-wrap; line-height: 1.65; margin-top: 14px; padding: 14px; background: #0f1419; border: 1px solid #2b3440; border-radius: 7px; }
    .status { margin-top: 12px; color: #aeb9c5; font-size: 14px; }
    .wake { margin-top: 10px; color: #80d1ff; font-size: 14px; }
    .heard { margin-top: 8px; color: #d2dae3; font-size: 14px; min-height: 20px; }
    .state { display: inline-flex; align-items: center; gap: 8px; margin-bottom: 12px; color: #d2dae3; font-size: 15px; }
    .dot { width: 9px; height: 9px; border-radius: 999px; background: #6f7d8b; }
    .dot.idle { background: #5fcb86; }
    .dot.armed { background: #80d1ff; }
    .dot.thinking { background: #f2c94c; }
    .dot.speaking { background: #d06b1f; }
  </style>
</head>
<body>
  <main>
    <h1>Home Voice Assistant</h1>
    <section class="panel">
      <div class="state"><span id="stateDot" class="dot"></span><span id="stateLabel">准备好了</span></div>
      <div class="row">
        <button id="talk" class="secondary">手动说话</button>
        <button id="stop" class="secondary">停止</button>
        <button id="send" class="secondary">发送文字</button>
        <button id="speak" class="secondary">朗读回答</button>
      </div>
      <textarea id="question" placeholder="这里仅显示真正的问题"></textarea>
      <div id="answer" class="answer"></div>
      <div id="status" class="status">准备好了</div>
      <div id="heard" class="heard"></div>
      <div id="wakeHint" class="wake">唤醒词：你好声龙</div>
    </section>
  </main>
  <script>
    const question = document.querySelector("#question");
    const answer = document.querySelector("#answer");
    const statusEl = document.querySelector("#status");
    const heardEl = document.querySelector("#heard");
    const stateDot = document.querySelector("#stateDot");
    const stateLabel = document.querySelector("#stateLabel");
    const talkBtn = document.querySelector("#talk");
    const stopBtn = document.querySelector("#stop");
    const sendBtn = document.querySelector("#send");
    const speakBtn = document.querySelector("#speak");
    const wakeWords = ["你好声龙", "你好神龙", "你好升龙", "你好生龙", "声龙", "神龙", "升龙", "生龙"];
    let wakeEnabled = true;
    let mode = "idle";
    let speaking = false;
    let recognizing = false;
    let armedTimer = null;
    let speechToken = 0;
    let resetNextAsk = false;
    let askToken = 0;
    let currentAskController = null;

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    let recognition = null;
    if (SpeechRecognition) {
      recognition = new SpeechRecognition();
      recognition.lang = "zh-CN";
      recognition.interimResults = false;
      recognition.continuous = false;
      recognition.onstart = () => {
        recognizing = true;
        talkBtn.disabled = true;
        statusEl.textContent = mode === "idle" ? "待机中，等待“你好声龙”" : "正在听你的问题";
      };
      recognition.onerror = event => {
        recognizing = false;
        if (event.error === "no-speech") {
          statusEl.textContent = mode === "armed" ? "没听到问题，继续等一下..." : "没听到声音，继续待机...";
        } else {
          statusEl.textContent = "语音识别失败：" + event.error;
        }
        talkBtn.disabled = false;
      };
      recognition.onend = () => {
        recognizing = false;
        talkBtn.disabled = false;
        if (wakeEnabled) setTimeout(startRecognition, 700);
      };
      recognition.onresult = event => {
        const results = Array.from(event.results).slice(event.resultIndex);
        const text = results.map(r => r[0].transcript).join("").trim();
        if (!text) return;
        heardEl.textContent = "听到：" + text;
        if (speaking && !findWake(text)) {
          statusEl.textContent = "正在回答；说唤醒词可打断";
          return;
        }
        handleSpeech(text);
      };
    } else {
      talkBtn.disabled = true;
      statusEl.textContent = "这个浏览器不支持语音识别，请用 Chrome 或 Edge。";
    }

    function setMode(nextMode, message) {
      mode = nextMode;
      stateDot.className = "dot " + nextMode;
      const labels = {
        idle: "待机中",
        armed: "我在听",
        thinking: "正在思考",
        speaking: "正在回答",
        manual: "手动收听"
      };
      stateLabel.textContent = labels[nextMode] || "准备好了";
      if (message) statusEl.textContent = message;
    }

    function startRecognition() {
      if (!recognition || recognizing) return;
      try {
        recognition.start();
      } catch (err) {
        statusEl.textContent = "监听启动失败：" + err.message;
      }
    }

    function stopRecognition() {
      if (!recognition) return;
      try { recognition.stop(); } catch (_) {}
    }

    function clearArmedTimer() {
      if (armedTimer) {
        clearTimeout(armedTimer);
        armedTimer = null;
      }
    }

    function armForQuestion(message = "我在，直接说你的问题") {
      clearArmedTimer();
      setMode("armed", message);
      beep(660, 0.08);
      stopRecognition();
      setTimeout(startRecognition, 250);
      armedTimer = setTimeout(() => {
        if (mode === "armed") {
          setMode("idle", "等待超时，已回到待机");
          if (wakeEnabled) startRecognition();
        }
      }, 10000);
    }

    function resetToIdle(message = "待机中，等待“你好声龙”") {
      clearArmedTimer();
      speaking = false;
      setMode("idle", message);
      if (wakeEnabled) setTimeout(startRecognition, 300);
    }

    function stopAll(message = "已停止") {
      wakeEnabled = true;
      clearArmedTimer();
      if (currentAskController) currentAskController.abort();
      askToken += 1;
      stopRecognition();
      speechSynthesis.cancel();
      speaking = false;
      question.value = "";
      answer.textContent = "";
      resetNextAsk = true;
      setMode("idle", message + "；仍在等待唤醒词");
      setTimeout(startRecognition, 500);
    }

    function beep(frequency, seconds) {
      try {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (!AudioContext) return;
        const ctx = new AudioContext();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.frequency.value = frequency;
        gain.gain.value = 0.05;
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start();
        setTimeout(() => { osc.stop(); ctx.close(); }, seconds * 1000);
      } catch (_) {}
    }

    function normalize(text) {
      return text.replace(/[，。！？,.!?\\s]/g, "");
    }

    function findWake(text) {
      const compact = normalize(text);
      for (const word of wakeWords) {
        const index = compact.indexOf(word);
        if (index >= 0) return { word, compact, index };
      }
      if (compact.includes("你好") && /[龙隆聋笼]/.test(compact)) {
        return { word: "你好", compact, index: compact.indexOf("你好") };
      }
      return null;
    }

    function stripWake(text, wake) {
      const compact = wake.compact;
      return compact.slice(wake.index + wake.word.length).replace(/^(请问|请|帮我|一下)/, "").trim();
    }

    function handleSpeech(text) {
      const wake = findWake(text);

      if (wake && (mode === "thinking" || mode === "speaking")) {
        question.value = "";
        answer.textContent = "";
        if (currentAskController) currentAskController.abort();
        askToken += 1;
        speechToken += 1;
        speechSynthesis.cancel();
        speaking = false;
        resetNextAsk = true;
        const command = stripWake(text, wake);
        if (command) {
          question.value = command;
          ask();
        } else {
          armForQuestion("已重新唤醒，直接说你的问题");
        }
        return;
      }

      if (mode === "manual") {
        question.value = text;
        ask();
        return;
      }

      if (mode === "armed") {
        clearArmedTimer();
        if (wake) {
          const command = stripWake(text, wake);
          if (command) {
            question.value = command;
            ask();
          } else {
            armForQuestion("我在，继续说你的问题");
          }
          return;
        }
        question.value = text;
        ask();
        return;
      }

      if (!wake) {
        statusEl.textContent = mode === "speaking" ? "正在回答；说唤醒词可打断" : "没听到唤醒词，继续待机";
        return;
      }

      const command = stripWake(text, wake);
      if (command) {
        question.value = command;
        ask();
      } else {
        question.value = "";
        armForQuestion();
      }
    }

    async function ask() {
      const text = question.value.trim();
      if (!text) return;
      clearArmedTimer();
      sendBtn.disabled = true;
      const token = ++askToken;
      currentAskController = new AbortController();
      setMode("thinking", "正在问助手...");
      answer.textContent = "";
      try {
        const res = await fetch("/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text, reset: resetNextAsk }),
          signal: currentAskController.signal
        });
        resetNextAsk = false;
        const data = await res.json();
        if (token !== askToken) return;
        if (!res.ok) throw new Error(data.error || res.statusText);
        answer.textContent = data.answer;
        setMode("speaking", "回答完成，正在朗读");
        speak(data.answer);
      } catch (err) {
        if (err.name === "AbortError" || token !== askToken) return;
        statusEl.textContent = "请求失败：" + err.message;
        resetToIdle("请求失败，已回到待机");
      } finally {
        if (token === askToken) {
          currentAskController = null;
          sendBtn.disabled = false;
        }
      }
    }

    function speak(text) {
      if (!("speechSynthesis" in window) || !text) {
        resetToIdle("回答完成，已回到待机");
        return;
      }
      speaking = true;
      const token = ++speechToken;
      setTimeout(startRecognition, 500);
      speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = "zh-CN";
      utterance.rate = 1;
      utterance.onend = () => {
        if (token !== speechToken) return;
        speaking = false;
        resetToIdle("回答完成，已回到待机");
      };
      utterance.onerror = () => {
        if (token !== speechToken) return;
        speaking = false;
        resetToIdle("朗读失败，已回到待机");
      };
      speechSynthesis.speak(utterance);
    }

    talkBtn.addEventListener("click", () => {
      clearArmedTimer();
      if (currentAskController) currentAskController.abort();
      askToken += 1;
      speechToken += 1;
      speechSynthesis.cancel();
      speaking = false;
      resetNextAsk = true;
      setMode("manual", "手动模式：请说问题");
      startRecognition();
    });
    stopBtn.addEventListener("click", () => stopAll());
    sendBtn.addEventListener("click", ask);
    speakBtn.addEventListener("click", () => speak(answer.textContent));
    setMode("idle", "待机中，等待“你好声龙”");
    setTimeout(startRecognition, 500);
    document.addEventListener("click", () => {
      if (wakeEnabled && !recognizing && mode === "idle") startRecognition();
    }, { once: true });
  </script>
</body>
</html>
"""


class AssistantHandler(BaseHTTPRequestHandler):
    gateway: AssistantGateway
    messages: list[dict[str, str]] = []

    def do_GET(self) -> None:
        if self.path not in ("/", "/index.html"):
            self.send_error(404)
            return
        self._send(200, INDEX_HTML.encode("utf-8"), "text/html; charset=utf-8")

    def do_POST(self) -> None:
        if self.path != "/ask":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            text = str(payload.get("text", "")).strip()
            if not text:
                raise ValueError("empty text")
            handler = type(self)
            if payload.get("reset"):
                handler.messages = []
            handler.messages.append({"role": "user", "content": text})
            handler.messages = handler.messages[-10:]
            answer = handler.gateway.answer_messages(handler.messages)
            handler.messages.append({"role": "assistant", "content": answer})
            handler.messages = handler.messages[-10:]
            body = json.dumps({"answer": answer}, ensure_ascii=False).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        except Exception as exc:
            body = json.dumps({"error": str(exc)}, ensure_ascii=False).encode("utf-8")
            self._send(500, body, "application/json; charset=utf-8")

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"{self.address_string()} - {fmt % args}")

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def serve(host: str = "127.0.0.1", port: int = 8787) -> None:
    settings = load_settings()
    AssistantHandler.gateway = AssistantGateway(settings)
    server = ThreadingHTTPServer((host, port), AssistantHandler)
    print(f"Listening on http://{host}:{port}")
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="Browser microphone client for Home Voice Assistant")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    serve(args.host, args.port)


if __name__ == "__main__":
    main()
