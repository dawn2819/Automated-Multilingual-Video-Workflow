import os
import subprocess
import logging
from pathlib import Path
from app.config import FFMPEG_PATH

logger = logging.getLogger("app.modules.preprocessor")

class VideoPreprocessor:
    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir)
        self.audio_dir = self.project_dir / "audio"
        self.source_dir = self.project_dir / "source"
        self.render_dir = self.project_dir / "render"
        
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self.render_dir.mkdir(parents=True, exist_ok=True)
        
    def process(self, video_path: str) -> dict:
        """
        Extracts mono audio.wav (16kHz, 16-bit PCM) for speech-to-text
        and extracts video_no_audio.mp4 (video track only).
        """
        video_path = Path(video_path)
        if not video_path.exists():
            raise FileNotFoundError(f"Source video not found: {video_path}")
            
        audio_output_path = self.audio_dir / "original_audio.wav"
        video_output_path = self.render_dir / "video_no_audio.mp4"
        
        logger.info(f"Preprocessing video: {video_path}")
        
        # 1. Extract audio (optimal for Whisper: 16kHz, mono, wav)
        audio_cmd = [
            FFMPEG_PATH, "-y",
            "-i", str(video_path),
            "-vn",
            "-acodec", "pcm_s16le",
            "-ar", "16000",
            "-ac", "1",
            str(audio_output_path)
        ]
        
        # 2. Extract video only (copy video stream, strip audio)
        video_cmd = [
            FFMPEG_PATH, "-y",
            "-i", str(video_path),
            "-an",
            "-vcodec", "copy",
            str(video_output_path)
        ]
        
        try:
            logger.info("Extracting audio stream...")
            subprocess.run(audio_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            logger.info(f"Audio extracted successfully: {audio_output_path}")
            
            logger.info("Extracting video-only stream...")
            subprocess.run(video_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            logger.info(f"Video-only extracted successfully: {video_output_path}")
            
            return {
                "audio_path": str(audio_output_path),
                "video_no_audio_path": str(video_output_path)
            }
            
        except subprocess.CalledProcessError as e:
            stderr = e.stderr.decode('utf-8', errors='ignore')
            logger.error(f"FFmpeg error: {stderr}", exc_info=True)
            raise RuntimeError(f"FFmpeg failed: {stderr}")
        except Exception as e:
            logger.error(f"Error during video preprocessing: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to preprocess video: {str(e)}")
