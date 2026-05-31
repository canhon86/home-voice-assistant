# Home Voice Assistant

一个适合家里 MiniPC / Ubuntu 24/7 运行的中文语音助手雏形。

当前推荐先跑最小闭环：

```text
文字输入 -> 局域网 Ollama(qwen3:8b) -> 文字回答
```

等麦克风和音箱准备好以后，再接：

```text
唤醒/按键触发 -> 录音 -> 语音转文字 -> LLM 问答 -> TTS 播放
```

## 现在这一步：借用 Win11 的 Ollama

Win11 上先确认 Ollama 有模型：

```powershell
ollama list
```

如果 Mini 要访问 Win11 的 Ollama，需要让 Ollama 监听局域网地址。Windows PowerShell 里可临时这样启动：

```powershell
$env:OLLAMA_HOST="0.0.0.0:11434"
ollama serve
```

然后确认 Windows 防火墙允许局域网访问 TCP `11434`。

Mini 上的 `.env` 这样设置，把 IP 改成 Win11 电脑的局域网 IP：

```env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://192.168.31.xxx:11434
OLLAMA_MODEL=qwen3:8b
```

从 Mini 测试：

```bash
curl http://192.168.31.xxx:11434/api/tags
```

## 安装

Ubuntu 上先装基础依赖：

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip portaudio19-dev libsndfile1 ffmpeg
```

创建虚拟环境：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

复制配置：

```bash
cp .env.example .env
```

## 运行

先不用麦克风，测试 Ollama 问答：

```bash
home-voice-assistant ask "用三句话介绍一下你自己"
```

临时借用 Windows 电脑的麦克风和扬声器：

```bash
home-voice-assistant serve --host 127.0.0.1 --port 8787
```

然后从 Windows 建一个 SSH 本地转发，把浏览器打开到 `http://127.0.0.1:8787`。浏览器负责语音识别和朗读，Ubuntu VM 负责调用 Ollama 回答。

列出声卡设备：

```bash
home-voice-assistant devices
```

有麦克风和 OpenAI API key 后，可以跑一次语音流程：

```bash
home-voice-assistant once
```

循环运行：

```bash
home-voice-assistant loop
```

## 唤醒词

第一版默认 `WAKE_MODE=press-enter`，这样没有唤醒词模型也能先确认链路。

后面要启用 openWakeWord：

```bash
pip install -e ".[wakeword]"
```

`.env`：

```env
WAKE_MODE=openwakeword
OPENWAKEWORD_MODEL_PATH=/path/to/your/wakeword_model.onnx
WAKE_THRESHOLD=0.55
```

## 路线图

- 第 1 步：文字问答跑通，Mini 访问 Win11 Ollama。
- 第 2 步：接 USB 麦克风和音箱，先用按 Enter 触发。
- 第 3 步：本地语音识别，例如 faster-whisper；本地 TTS，例如 Piper。
- 第 4 步：接入 Home Assistant，让助手能查状态、开关设备、执行场景。
- 第 5 步：加入记忆和个性化偏好，例如常用称呼、房间布局、设备别名、回答风格。
- 第 6 步：加入更多环境感知，例如摄像头/人体存在传感器/房间噪声/时间段，再做“察言观色”。
