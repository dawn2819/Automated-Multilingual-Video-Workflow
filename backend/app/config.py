import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file if it exists
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent.parent
WORKSPACE_DIR = BASE_DIR
STORAGE_DIR = WORKSPACE_DIR / "storage"
PROJECTS_DIR = STORAGE_DIR / "projects"

# Ensure directories exist
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

# Ollama Configuration
OLLAMA_API_URL = os.getenv("OLLAMA_API_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2:7b") # default model, can be llama3, qwen2:7b, etc.

# Faster Whisper Configuration
# Options: "tiny", "base", "small", "medium", "large-v3"
# "base" is a good default for local CPU/GPU speed-accuracy trade-off
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "base")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu") # "cpu", "cuda", "auto"

# TTS Configuration
# Options: "chattts", "edge-tts", "piper"
TTS_ENGINE = os.getenv("TTS_ENGINE", "chattts")
CHATTTS_SEED = int(os.getenv("CHATTTS_SEED", "2222"))
CHATTTS_TEMPERATURE = float(os.getenv("CHATTTS_TEMPERATURE", "0.3"))
CHATTTS_COMPILE = os.getenv("CHATTTS_COMPILE", "False").lower() == "true"

# Piper TTS Configuration
PIPER_MODEL_DIR = STORAGE_DIR / "models" / "piper"
PIPER_MODEL_PATH = PIPER_MODEL_DIR / "vi_VN-vais1000-medium.onnx"
PIPER_CONFIG_PATH = PIPER_MODEL_DIR / "vi_VN-vais1000-medium.onnx.json"
# Tunnel Configuration
TUNNEL_SERVICE = os.getenv("TUNNEL_SERVICE", "cloudflare").lower()  # "cloudflare" or "ngrok"
NGROK_AUTHTOKEN = os.getenv("NGROK_AUTHTOKEN", "")
NGROK_DOMAIN = os.getenv("NGROK_DOMAIN", "")
# FFmpeg Configuration
try:
    import imageio_ffmpeg
    FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()
except ImportError:
    FFMPEG_PATH = os.getenv("FFMPEG_PATH", "ffmpeg")


# Supported output languages
SUPPORTED_LANGUAGES = {
    "vi": "Vietnamese",
    "en": "English",
    "ja": "Japanese",
    "ko": "Korean"
}

# Configure pydub to use the correct FFmpeg executable
try:
    from pydub import AudioSegment
    AudioSegment.converter = FFMPEG_PATH
except ImportError:
    pass

