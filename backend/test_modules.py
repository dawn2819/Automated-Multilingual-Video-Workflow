import os
import sys
from pathlib import Path

# Add backend directory to path
sys.path.append(str(Path(__file__).resolve().parent))

print("=== AI Media Localization Factory: Environment Verification ===")
print(f"Python Executable: {sys.executable}")
print(f"Python Version: {sys.version}")
print("")

errors = 0

# Test 1: Import core packages
print("[*] Test 1: Testing package imports...")
try:
    import fastapi
    print("  [OK] fastapi imported successfully.")
except ImportError as e:
    print(f"  [FAIL] fastapi import failed: {e}")
    errors += 1

try:
    import yt_dlp
    print("  [OK] yt_dlp imported successfully.")
except ImportError as e:
    print(f"  [FAIL] yt_dlp import failed: {e}")
    errors += 1

try:
    import faster_whisper
    print("  [OK] faster_whisper imported successfully.")
except ImportError as e:
    print(f"  [FAIL] faster_whisper import failed: {e}")
    errors += 1

try:
    import edge_tts
    print("  [OK] edge_tts imported successfully.")
except ImportError as e:
    print(f"  [FAIL] edge_tts import failed: {e}")
    errors += 1

try:
    import pydub
    print("  [OK] pydub imported successfully.")
except ImportError as e:
    print(f"  [FAIL] pydub import failed: {e}")
    errors += 1

try:
    import ollama
    print("  [OK] ollama imported successfully.")
except ImportError as e:
    print(f"  [FAIL] ollama import failed: {e}")
    errors += 1

# Test 2: Check FFmpeg Path & execution
print("\n[*] Test 2: Checking FFmpeg path...")
try:
    from app.config import FFMPEG_PATH
    print(f"  [OK] FFMPEG_PATH resolved to: {FFMPEG_PATH}")
    if os.path.exists(FFMPEG_PATH):
        print("  [OK] FFmpeg executable exists at this location.")
    else:
        print("  [WARNING] FFmpeg executable path does not exist physically (could be a system command if on PATH).")
except Exception as e:
    print(f"  [FAIL] Failed to resolve FFmpeg path: {e}")
    errors += 1

# Test 3: Check pydub converter configuration
print("\n[*] Test 3: Verifying pydub configuration...")
try:
    from pydub import AudioSegment
    print(f"  [OK] pydub converter is assigned to: {AudioSegment.converter}")
except Exception as e:
    print(f"  [FAIL] pydub converter check failed: {e}")
    errors += 1

# Test 4: Ollama connection test (non-blocking warning)
print("\n[*] Test 4: Testing connection to local Ollama service...")
try:
    from app.config import OLLAMA_API_URL, OLLAMA_MODEL
    client = ollama.Client(host=OLLAMA_API_URL)
    models = client.list().get("models", [])
    print(f"  [OK] Ollama is connected. Available models: {[m['name'] for m in models]}")
except Exception as e:
    print(f"  [WARNING] Could not connect to local Ollama service: {e}")
    print("            (This is normal if the Ollama service is not running yet. The app will run in mock translation mode.)")

print("\n=== Verification Summary ===")
if errors == 0:
    print("  [SUCCESS] All core tests passed successfully! The environment is ready.")
    sys.exit(0)
else:
    print(f"  [FAILED] Found {errors} import/configuration errors. Please review logs.")
    sys.exit(1)
