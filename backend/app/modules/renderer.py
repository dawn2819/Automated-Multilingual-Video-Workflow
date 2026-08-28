import os
import shutil
import subprocess
import logging
from pathlib import Path
from app.config import FFMPEG_PATH

logger = logging.getLogger("app.modules.renderer")

class VideoRenderer:
    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir)
        self.render_dir = self.project_dir / "render"
        self.render_dir.mkdir(parents=True, exist_ok=True)
        
    def render(self, video_no_audio_path: str, mixed_audio_path: str, srt_path: str, target_lang: str, burn_subtitles: bool = True, mirror_video: bool = False) -> str:
        """
        Combines the muted video and the mixed audio.
        Optionally burns subtitles into the video track and/or mirrors the video.
        """
        output_path = self.render_dir / f"final_{target_lang}.mp4"
        logger.info(f"Rendering final video to: {output_path} (Burn subtitles: {burn_subtitles}, Mirror: {mirror_video})")
        
        # Temporary subtitle file in current directory to avoid Windows path escaping issues with FFmpeg's subtitles filter
        temp_srt_name = f"temp_sub_{target_lang}.srt"
        temp_srt_path = Path(temp_srt_name)
        
        try:
            # Build filters
            filters = []
            if mirror_video:
                filters.append("hflip")
            if burn_subtitles and srt_path:
                shutil.copy2(srt_path, temp_srt_path)
                logger.info(f"Copied subtitle to temporary file: {temp_srt_path}")
                filters.append(f"subtitles={temp_srt_name}")
                
            if filters:
                # We must re-encode when using video filters
                vf_arg = ",".join(filters)
                cmd = [
                    FFMPEG_PATH, "-y",
                    "-i", video_no_audio_path,
                    "-i", mixed_audio_path,
                    "-vf", vf_arg,
                    "-c:v", "libx264",
                    "-preset", "medium",
                    "-crf", "22",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-map", "0:v:0",
                    "-map", "1:a:0",
                    str(output_path)
                ]
            else:
                # No filters: Fast copy of video stream, just mux audio
                cmd = [
                    FFMPEG_PATH, "-y",
                    "-i", video_no_audio_path,
                    "-i", mixed_audio_path,
                    "-c:v", "copy",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-map", "0:v:0",
                    "-map", "1:a:0",
                    str(output_path)
                ]
                
            logger.info(f"Running FFmpeg render command: {' '.join(cmd)}")
            result = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            logger.info(f"Rendering completed successfully: {output_path}")
            
            return str(output_path)
            
        except subprocess.CalledProcessError as e:
            stderr = e.stderr.decode('utf-8', errors='ignore')
            logger.error(f"FFmpeg render error: {stderr}", exc_info=True)
            raise RuntimeError(f"FFmpeg rendering failed: {stderr}")
        except Exception as e:
            logger.error(f"Error during video rendering: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to render video: {str(e)}")
        finally:
            # Clean up temporary srt file
            if temp_srt_path.exists():
                try:
                    os.remove(temp_srt_path)
                    logger.info("Cleaned up temporary subtitle file.")
                except OSError:
                    pass
