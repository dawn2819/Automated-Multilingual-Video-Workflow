import os
import sys
import subprocess
import logging
import shutil
from pathlib import Path

logger = logging.getLogger("app.modules.separator")

class AudioSeparator:
    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir)
        self.audio_dir = self.project_dir / "audio"
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        
    def separate(self, audio_path: str) -> dict:
        """
        Separates the input audio into vocals.wav and background_music.wav using Demucs.
        Returns paths to the separated files.
        """
        audio_path = Path(audio_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"Input audio not found: {audio_path}")
            
        logger.info(f"Starting vocal separation for: {audio_path}")
        
        # We output to a temporary subfolder in the audio directory
        out_dir = self.audio_dir / "separated"
        out_dir.mkdir(parents=True, exist_ok=True)
        
        # Ensure a standard ffmpeg.exe exists in storage/bin and is in the PATH
        try:
            from app.config import STORAGE_DIR, FFMPEG_PATH
            bin_dir = STORAGE_DIR / "bin"
            bin_dir.mkdir(parents=True, exist_ok=True)
            ffmpeg_exe = bin_dir / "ffmpeg.exe"
            if not ffmpeg_exe.exists():
                logger.info(f"Copying FFmpeg binary to {ffmpeg_exe} for Demucs subprocess...")
                shutil.copy2(FFMPEG_PATH, ffmpeg_exe)
            
            # Prepare environment
            env = os.environ.copy()
            env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
        except Exception as e:
            logger.warning(f"Failed to prepare local FFmpeg path: {e}")
            env = None

        python_exe = sys.executable
        # Command to run demucs: python -m demucs --two-stems vocals -o <out_dir> <audio_path>
        cmd = [
            python_exe, "-m", "demucs",
            "--two-stems", "vocals",
            "-o", str(out_dir),
            str(audio_path)
        ]
        
        try:
            logger.info(f"Running Demucs command: {' '.join(cmd)}")
            # We run it synchronously as part of the pipeline
            result = subprocess.run(cmd, env=env, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            logger.info("Demucs completed separation successfully.")
            
            # Demucs output structure: out_dir / <model_name> / <audio_filename_no_ext> / vocals.wav and no_vocals.wav
            # Default model name is htdemucs
            model_dir = out_dir / "htdemucs" / audio_path.stem
            
            vocals_src = model_dir / "vocals.wav"
            bg_music_src = model_dir / "no_vocals.wav"
            
            if not vocals_src.exists() or not bg_music_src.exists():
                # Try finding in other model subdirectories if htdemucs wasn't used
                subdirs = list(out_dir.glob("**/vocals.wav"))
                if subdirs:
                    vocals_src = subdirs[0]
                    bg_music_src = vocals_src.parent / "no_vocals.wav"
                else:
                    raise FileNotFoundError(f"Could not locate separated files in output directory: {out_dir}")
            
            # Copy them to the main audio folder with standardized names
            vocals_dest = self.audio_dir / "vocals.wav"
            bg_music_dest = self.audio_dir / "background_music.wav"
            
            shutil.copy2(vocals_src, vocals_dest)
            shutil.copy2(bg_music_src, bg_music_dest)
            logger.info(f"Vocals saved to: {vocals_dest}")
            logger.info(f"Background music saved to: {bg_music_dest}")
            
            # Clean up the demucs output folder to save disk space
            try:
                shutil.rmtree(out_dir)
            except Exception as e:
                logger.warning(f"Failed to clean up temporary separation directory: {e}")
                
            return {
                "vocals_path": str(vocals_dest),
                "background_music_path": str(bg_music_dest)
            }
            
        except subprocess.CalledProcessError as e:
            stderr = e.stderr.decode('utf-8', errors='ignore')
            stdout = e.stdout.decode('utf-8', errors='ignore')
            logger.error(f"Demucs separation error. Stdout: {stdout}\nStderr: {stderr}", exc_info=True)
            raise RuntimeError(f"Demucs separation failed: {stderr}")
        except Exception as e:
            logger.error(f"Error during audio separation: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to separate audio: {str(e)}")
