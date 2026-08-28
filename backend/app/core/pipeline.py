import os
import threading
import json
import time
import logging
import traceback
from pathlib import Path
from app.config import PROJECTS_DIR
from app.modules.collector import VideoCollector
from app.modules.preprocessor import VideoPreprocessor
from app.modules.separator import AudioSeparator
from app.modules.transcriber import AudioTranscriber
from app.modules.translator import VideoTranslator
from app.modules.voice_gen import VoiceGenerator
from app.modules.subtitle import SubtitleGenerator
from app.modules.mixer import AudioMixer
from app.modules.renderer import VideoRenderer
from app.modules.qc_agent import QualityControlAgent

logger = logging.getLogger("app.core.pipeline")

class LocalizationPipeline:
    _lock = threading.Lock()

    def __init__(self, project_id: str):
        self.project_id = project_id
        self.project_dir = PROJECTS_DIR / project_id
        self.project_dir.mkdir(parents=True, exist_ok=True)
        self.status_file = self.project_dir / "status.json"
        if not self.status_file.exists():
            self._write_status("pending", 0, "Initialized project pipeline")
        
    def _write_status(self, status: str, progress: int, step: str, error: str = None, result: dict = None):
        """
        Saves current status to status.json with thread-safe locking.
        """
        status_data = {
            "project_id": self.project_id,
            "status": status,
            "progress": progress,
            "step": step,
            "error": error,
            "updated_at": time.time(),
            "result": result,
            "target_language": getattr(self, "target_lang", "vi")
        }
        
        with self._lock:
            try:
                with open(self.status_file, "w", encoding="utf-8") as f:
                    json.dump(status_data, f, ensure_ascii=False, indent=4)
            except OSError as e:
                logger.error(f"Failed to write status file: {str(e)}")

    def get_status(self) -> dict:
        """
        Reads status from status.json with thread-safe locking.
        """
        if not self.status_file.exists():
            return {
                "project_id": self.project_id,
                "status": "unknown",
                "progress": 0,
                "step": "Status file not found",
                "error": None
            }
            
        with self._lock:
            try:
                with open(self.status_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                pass
                
        # Return fallback if read fails temporarily
        return {
            "project_id": self.project_id,
            "status": "processing",
            "progress": 5,
            "step": "Reading status...",
            "error": None
        }



    def run(self, url: str, target_lang: str, gender: str = "female", burn_subtitles: bool = True, mirror_video: bool = False, tts_engine: str = "chattts", chattts_seed: int = 2222, douyin_cookie: str = "", user_agent: str = ""):
        """
        Runs the full end-to-end media localization pipeline.
        This is synchronous and should be run in a background thread.
        """
        logger.info(f"Starting pipeline run for project {self.project_id}")
        self.target_lang = target_lang

        
        try:
            # Step 1: Download Video
            self._write_status("processing", 10, "Downloading video from platform...", result=None)
            collector = VideoCollector(self.project_dir)
            download_result = collector.download(url, douyin_cookie, user_agent)
            video_path = download_result["video_path"]
            metadata = download_result["metadata"]
            
            # Save metadata reference
            self._write_status("processing", 25, "Extracting audio and video streams...", result={"metadata": metadata})
            
            # Step 2: Split Audio/Video
            preprocessor = VideoPreprocessor(self.project_dir)
            prep_result = preprocessor.process(video_path)
            audio_path = prep_result["audio_path"]
            video_no_audio_path = prep_result["video_no_audio_path"]
            
            # Step 2.5: Separate vocals and background music
            self._write_status("processing", 30, "Separating vocals and music (Demucs)...")
            separator = AudioSeparator(self.project_dir)
            sep_result = separator.separate(audio_path)
            vocals_path = sep_result["vocals_path"]
            background_music_path = sep_result["background_music_path"]
            
            # Step 3: Transcription
            self._write_status("processing", 40, "Transcribing original vocals (Speech-to-Text)...")
            transcriber = AudioTranscriber(self.project_dir)
            trans_result = transcriber.transcribe(vocals_path)
            original_transcript_path = trans_result["transcript_path"]
            
            # Step 4: Translation (Ollama Local LLM)
            self._write_status("processing", 55, f"Translating script to {target_lang} (Ollama)...")
            translator = VideoTranslator(self.project_dir)
            trans_result = translator.translate(original_transcript_path, target_lang)
            translated_transcript_path = trans_result["translated_path"]
            translated_segments = trans_result["segments"]
            
            # Step 5: TTS (Edge TTS or ChatTTS)
            self._write_status("processing", 70, "Synthesizing voice track and aligning timelines...")
            voice_gen = VoiceGenerator(self.project_dir)
            voice_track_path = voice_gen.generate_voice_track(
                translated_segments, target_lang, gender, tts_engine=tts_engine, chattts_seed=chattts_seed
            )
            
            # Step 6: Generate Subtitle SRT file
            self._write_status("processing", 80, "Generating subtitles...")
            subtitle_gen = SubtitleGenerator(self.project_dir)
            srt_path = subtitle_gen.generate_srt(translated_segments, target_lang)
            
            # Step 7: Mix Audio
            self._write_status("processing", 85, "Mixing voice track with background audio...")
            mixer = AudioMixer(self.project_dir)
            mixed_audio_path = mixer.mix(background_music_path, vocals_path, voice_track_path, translated_segments, target_lang)
            
            # Step 8: Render Final Video
            self._write_status("processing", 90, "Rendering final localized MP4 video...")
            renderer = VideoRenderer(self.project_dir)
            final_video_path = renderer.render(
                video_no_audio_path,
                mixed_audio_path,
                srt_path,
                target_lang,
                burn_subtitles=burn_subtitles,
                mirror_video=mirror_video
            )
            
            # Step 9: Quality Control
            self._write_status("processing", 95, "Running Quality Control evaluation...")
            qc_agent = QualityControlAgent(self.project_dir)
            qc_report = qc_agent.evaluate(original_transcript_path, translated_transcript_path, target_lang)
            
            # Completed!
            relative_video_path = f"/api/projects/{self.project_id}/video"
            
            final_result = {
                "metadata": metadata,
                "qc_report": qc_report,
                "final_video_url": relative_video_path,
                "srt_path": str(srt_path),
                "translated_transcript_path": str(translated_transcript_path)
            }
            
            self._write_status("completed", 100, "Localization complete!", result=final_result)
            logger.info(f"Pipeline run completed successfully for project {self.project_id}")
            
        except Exception as e:
            error_msg = str(e)
            stack_trace = traceback.format_exc()
            logger.error(f"Error in pipeline run for project {self.project_id}: {error_msg}\n{stack_trace}")
            self._write_status("failed", 100, f"Error: {error_msg}", error=error_msg)
