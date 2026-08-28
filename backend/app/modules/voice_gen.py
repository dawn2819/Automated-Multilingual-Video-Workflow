import os
import re
import asyncio
import logging
import subprocess
from pathlib import Path
from pydub import AudioSegment
import edge_tts
from app.config import SUPPORTED_LANGUAGES, FFMPEG_PATH, PIPER_MODEL_DIR, PIPER_MODEL_PATH, PIPER_CONFIG_PATH

logger = logging.getLogger("app.modules.voice_gen")

def remove_vietnamese_accents(text: str) -> str:
    """
    Removes accents/diacritics from Vietnamese text for compatibility with ChatTTS.
    """
    patterns = {
        '[àáảãạăằắẳẵặâầấẩẫậ]': 'a',
        '[ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬ]': 'A',
        '[èéẻẽẹêềếểễệ]': 'e',
        '[ÈÉẺẼẸÊỀẾỂỄỆ]': 'E',
        '[ìíỉĩị]': 'i',
        '[ÌÍỈĨỊ]': 'I',
        '[òóỏõọôồốổỗộơờớởỡợ]': 'o',
        '[ÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢ]': 'O',
        '[ùúủũụưừứửữự]': 'u',
        '[ÙÚỦŨỤƯỪỨỬỮỰ]': 'U',
        '[ỳýỷỹỵ]': 'y',
        '[ỲÝỶỸỲ]': 'Y',
        '[đ]': 'd',
        '[Đ]': 'D'
    }
    for pattern, repl in patterns.items():
        text = re.sub(pattern, repl, text)
    return text

# Mapping of language & gender to edge-tts voice names
VOICES = {
    "vi": {
        "female": "vi-VN-HoaiMyNeural",
        "male": "vi-VN-NamMinhNeural",
    },
    "en": {
        "female": "en-US-AriaNeural",
        "male": "en-US-GuyNeural",
    },
    "ja": {
        "female": "ja-JP-NanamiNeural",
        "male": "ja-JP-KeitaNeural",
    },
    "ko": {
        "female": "ko-KR-SunHiNeural",
        "male": "ko-KR-InJoonNeural",
    }
}

class VoiceGenerator:
    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir)
        self.audio_dir = self.project_dir / "audio"
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        
    def _ensure_piper_models_downloaded(self):
        """
        Ensures the Vietnamese Piper ONNX model and its config json are downloaded.
        """
        import httpx
        PIPER_MODEL_DIR.mkdir(parents=True, exist_ok=True)
        
        onnx_url = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/vi/vi_VN/vais1000/medium/vi_VN-vais1000-medium.onnx"
        json_url = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/vi/vi_VN/vais1000/medium/vi_VN-vais1000-medium.onnx.json"
        
        for url, dest in [(onnx_url, PIPER_MODEL_PATH), (json_url, PIPER_CONFIG_PATH)]:
            if not dest.exists():
                logger.info(f"Downloading Piper model file from {url} to {dest}...")
                try:
                    with httpx.stream("GET", url, follow_redirects=True) as r:
                        if r.status_code == 200:
                            with open(dest, "wb") as f:
                                for chunk in r.iter_bytes():
                                    f.write(chunk)
                            logger.info(f"Successfully downloaded {dest.name}")
                        else:
                            raise RuntimeError(f"HTTP error {r.status_code}")
                except Exception as e:
                    logger.error(f"Failed to download Piper model file from {url}: {str(e)}")
                    raise RuntimeError(f"Failed to download Piper voice model: {str(e)}")

    async def _generate_segment_audio(self, text: str, voice: str, output_path: Path):
        """
        Calls edge-tts to generate speech for a single text block.
        """
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(str(output_path))

    def generate_voice_track(self, translated_segments: list, target_lang: str, gender: str = "female", tts_engine: str = "chattts", chattts_seed: int = 2222) -> str:
        """
        Generates individual TTS segments, stretches/compresses them if necessary
        to fit their duration, and merges them into a single timeline-synced audio track.
        Supports offline ChatTTS (with fallback) and online Edge-TTS.
        """
        logger.info(f"Generating voice track using engine: {tts_engine} (lang: {target_lang}, gender: {gender})")
        
        temp_dir = self.audio_dir / "temp_segments"
        temp_dir.mkdir(parents=True, exist_ok=True)
        
        segment_files = []
        
        pronounceable_pattern = re.compile(
            r'[a-zA-Z0-9\u00C0-\u1EF9\u4e00-\u9fa5\u3040-\u309F\u30A0-\u30FF\uac00-\ud7a3]'
        )
        
        # Determine whether to run ChatTTS or Piper
        use_chattts_run = (tts_engine == "chattts")
        use_piper_run = (tts_engine == "piper")
        
        if use_chattts_run:
            try:
                import ChatTTS
                import torch
                import gc
                import numpy as np
                from scipy.io import wavfile
                
                logger.info("Initializing ChatTTS engine...")
                chat = ChatTTS.Chat()
                # Load models using huggingface hub cache
                chat.load(source="huggingface")
                
                logger.info(f"Sampling speaker voice with seed: {chattts_seed}")
                torch.manual_seed(chattts_seed)
                spk = chat.sample_random_speaker()
                
                params_infer_code = ChatTTS.Chat.InferCodeParams(
                    spk_emb=spk,
                    temperature=0.3
                )
                
                for idx, seg in enumerate(translated_segments):
                    text = seg.get("text", "")
                    start = seg["start"]
                    end = seg["end"]
                    duration = max(0.01, end - start)
                    
                    seg_output_path = temp_dir / f"seg_{idx}.wav"
                    
                    # Check if text contains pronounceable characters
                    is_empty_or_no_words = not text or not pronounceable_pattern.search(text)
                    
                    if is_empty_or_no_words:
                        logger.warning(
                            f"Segment {idx} has empty/unpronounceable text: '{text}'. "
                            f"Generating silent segment of {duration:.2f}s."
                        )
                        silent_segment = AudioSegment.silent(duration=int(duration * 1000), frame_rate=44100)
                        silent_segment.export(str(seg_output_path), format="wav")
                    else:
                        processed_text = text
                        # Standard ChatTTS does not natively support Vietnamese diacritics.
                        # Convert to unaccented characters to prevent vocabulary warnings and audio skips.
                        if target_lang == "vi":
                            processed_text = remove_vietnamese_accents(text)
                            logger.info(f"Converted Vietnamese text to unaccented for ChatTTS: '{text}' -> '{processed_text}'")
                        
                        logger.info(f"Synthesizing segment {idx} via ChatTTS: '{processed_text}'")
                        wavs = chat.infer([processed_text], params_infer_code=params_infer_code, skip_refine_text=True)
                        
                        if len(wavs) > 0:
                            wav_data = wavs[0].squeeze()
                            # Convert to 16-bit PCM WAV (int16) at 24000Hz samplerate
                            wav_int16 = (wav_data * 32767).astype(np.int16)
                            wavfile.write(str(seg_output_path), 24000, wav_int16)
                        else:
                            raise RuntimeError("ChatTTS generated empty waveform")
                            
                    segment_files.append({
                        "index": idx,
                        "start": start,
                        "end": end,
                        "duration": duration,
                        "file_path": seg_output_path
                    })
                
                # Unload ChatTTS from memory and release VRAM immediately
                logger.info("Unloading ChatTTS and clearing CUDA cache to free VRAM...")
                try:
                    chat.unload()
                except:
                    pass
                del chat
                gc.collect()
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    
            except Exception as e:
                logger.error(f"ChatTTS execution failed: {str(e)}. Falling back to online Edge-TTS.", exc_info=True)
                use_chattts_run = False
                # Reset segments list and clean up files to retry using Edge-TTS
                segment_files = []
                for f in temp_dir.glob("seg_*"):
                    try:
                        os.remove(f)
                    except:
                        pass
        elif use_piper_run:
            try:
                import wave
                from piper import PiperVoice
                
                logger.info("Initializing Piper-TTS engine...")
                self._ensure_piper_models_downloaded()
                
                # Load Piper voice model on CPU (very fast, no GPU conflicts)
                voice = PiperVoice.load(str(PIPER_MODEL_PATH), str(PIPER_CONFIG_PATH), use_cuda=False)
                logger.info("Piper model loaded successfully.")
                
                for idx, seg in enumerate(translated_segments):
                    text = seg.get("text", "")
                    start = seg["start"]
                    end = seg["end"]
                    duration = max(0.01, end - start)
                    
                    seg_output_path = temp_dir / f"seg_{idx}.wav"
                    
                    is_empty_or_no_words = not text or not pronounceable_pattern.search(text)
                    
                    if is_empty_or_no_words:
                        logger.warning(
                            f"Segment {idx} has empty/unpronounceable text: '{text}'. "
                            f"Generating silent segment of {duration:.2f}s."
                        )
                        silent_segment = AudioSegment.silent(duration=int(duration * 1000), frame_rate=44100)
                        silent_segment.export(str(seg_output_path), format="wav")
                    else:
                        # Piper supports accented Vietnamese natively!
                        logger.info(f"Synthesizing segment {idx} via Piper-TTS: '{text}'")
                        with wave.open(str(seg_output_path), "wb") as wav_file:
                            voice.synthesize_wav(text, wav_file)
                            
                    segment_files.append({
                        "index": idx,
                        "start": start,
                        "end": end,
                        "duration": duration,
                        "file_path": seg_output_path
                    })
                
                # Release memory
                del voice
                
            except Exception as e:
                logger.error(f"Piper-TTS execution failed: {str(e)}. Falling back to online Edge-TTS.", exc_info=True)
                use_piper_run = False
                # Reset segments list and clean up files to retry using Edge-TTS
                segment_files = []
                for f in temp_dir.glob("seg_*"):
                    try:
                        os.remove(f)
                    except:
                        pass
        
        # Edge-TTS run (either by selection or as a fallback)
        if not use_chattts_run and not use_piper_run:
            logger.info("Using online Edge-TTS engine...")
            
            # Select voice
            lang_voices = VOICES.get(target_lang, VOICES["vi"])
            voice_name = lang_voices.get(gender, lang_voices["female"])
            
            for idx, seg in enumerate(translated_segments):
                text = seg.get("text", "")
                start = seg["start"]
                end = seg["end"]
                duration = max(0.01, end - start)
                
                seg_output_path = temp_dir / f"seg_{idx}.wav"
                
                is_empty_or_no_words = not text or not pronounceable_pattern.search(text)
                
                if is_empty_or_no_words:
                    logger.warning(
                        f"Segment {idx} has empty/unpronounceable text: '{text}'. "
                        f"Generating silent segment of {duration:.2f}s."
                    )
                    silent_segment = AudioSegment.silent(duration=int(duration * 1000), frame_rate=44100)
                    silent_segment.export(str(seg_output_path), format="wav")
                else:
                    logger.info(f"Synthesizing segment {idx} via Edge-TTS: '{text}'")
                    temp_mp3 = temp_dir / f"seg_{idx}.mp3"
                    try:
                        # Run the async edge-tts generator using asyncio.run
                        asyncio.run(self._generate_segment_audio(text, voice_name, temp_mp3))
                        
                        # Convert MP3 to WAV using ffmpeg (which doesn't require ffprobe)
                        cmd = [
                            FFMPEG_PATH, "-y",
                            "-i", str(temp_mp3),
                            str(seg_output_path)
                        ]
                        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    except Exception as e:
                        logger.warning(
                            f"Failed to generate TTS for segment {idx} ('{text}'): {str(e)}. "
                            f"Falling back to silent segment of {duration:.2f}s."
                        )
                        silent_segment = AudioSegment.silent(duration=int(duration * 1000), frame_rate=44100)
                        silent_segment.export(str(seg_output_path), format="wav")
                    finally:
                        if temp_mp3.exists():
                            try:
                                os.remove(temp_mp3)
                            except OSError:
                                pass
                
                segment_files.append({
                    "index": idx,
                    "start": start,
                    "end": end,
                    "duration": duration,
                    "file_path": seg_output_path
                })

        # 2. Process and compile timeline-synced track using pydub
        logger.info("Aligning generated voice segments to timeline...")
        
        # Find the total length of the video from the last segment
        total_duration_sec = 0.0
        if segment_files:
            total_duration_sec = max(seg["end"] for seg in segment_files) + 2.0 # Add small padding
            
        # Create silent base track (in milliseconds)
        # Sample rate: 44100Hz, stereo
        final_track = AudioSegment.silent(duration=int(total_duration_sec * 1000), frame_rate=44100)
        
        for seg in segment_files:
            start_ms = int(seg["start"] * 1000)
            duration_ms = int(seg["duration"] * 1000)
            
            if not seg["file_path"].exists():
                logger.warning(f"Audio file for segment {seg['index']} is missing.")
                continue
                
            # Read explicitly as format="wav" to bypass ffprobe requirement (uses native python wave decoder)
            seg_audio = AudioSegment.from_file(seg["file_path"], format="wav")
            orig_seg_len_ms = len(seg_audio)
            
            # If the generated speech is longer than the allowed time slot, speed it up
            if orig_seg_len_ms > duration_ms and duration_ms > 0:
                speed_ratio = orig_seg_len_ms / duration_ms
                logger.info(f"Segment {seg['index']} is too long ({orig_seg_len_ms/1000:.2f}s vs {seg['duration']:.2f}s). Speeding up by {speed_ratio:.2f}x.")
                
                # Limit speedup to maximum 1.5x to prevent extreme distortion
                if speed_ratio > 1.5:
                    speed_ratio = 1.5
                    
                try:
                    # pydub speedup function (uses pitch-preserving algorithm)
                    seg_audio = seg_audio.speedup(playback_speed=speed_ratio, chunk_size=150, crossfade=25)
                except Exception as e:
                    logger.error(f"Failed to speedup segment {seg['index']}: {str(e)}")
            
            # Overlay this segment onto the final track at its start timestamp
            final_track = final_track.overlay(seg_audio, position=start_ms)
            
            # Clean up temp file
            try:
                os.remove(seg["file_path"])
            except OSError:
                pass
                
        # Clean up temp directory
        try:
            os.rmdir(temp_dir)
        except OSError:
            pass
            
        # Save the final compiled voice track
        output_track_path = self.audio_dir / f"voice_{target_lang}.wav"
        final_track.export(output_track_path, format="wav")
        logger.info(f"Compiled voice track saved to {output_track_path}")
        
        return str(output_track_path)
