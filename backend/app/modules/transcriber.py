import os
import json
import logging
from pathlib import Path
from app.config import WHISPER_MODEL_SIZE, WHISPER_DEVICE

logger = logging.getLogger("app.modules.transcriber")

class AudioTranscriber:
    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir)
        self.transcript_dir = self.project_dir / "transcript"
        self.transcript_dir.mkdir(parents=True, exist_ok=True)
        
    def transcribe(self, audio_path: str) -> dict:
        """
        Transcribes the audio file using faster-whisper.
        Saves the transcript to transcript/original_transcript.json.
        """
        logger.info(f"Initializing Whisper model ({WHISPER_MODEL_SIZE}) on device: {WHISPER_DEVICE}")
        
        # We import faster_whisper inside the method to avoid loading it at startup if not needed
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            logger.error("faster-whisper is not installed. Please check requirements.")
            raise RuntimeError("faster-whisper not installed.")
            
        # compute_type="int8" is very fast and uses less RAM on CPU. 
        # If running on CUDA, we can use "float16" or "int8_float16"
        compute_type = "int8"
        if WHISPER_DEVICE == "cuda":
            compute_type = "float16"
        elif WHISPER_DEVICE == "auto":
            # Let WhisperModel decide, but we fallback to CPU safe settings
            pass
            
        try:
            model = WhisperModel(WHISPER_MODEL_SIZE, device=WHISPER_DEVICE, compute_type=compute_type)
            
            logger.info(f"Starting transcription for: {audio_path}")
            segments, info = model.transcribe(audio_path, beam_size=5, word_timestamps=False)
            
            detected_language = info.language
            language_probability = info.language_probability
            logger.info(f"Detected language: {detected_language} (confidence: {language_probability:.2f})")
            
            transcript_segments = []
            for segment in segments:
                transcript_segments.append({
                    "start": round(segment.start, 2),
                    "end": round(segment.end, 2),
                    "text": segment.text.strip(),
                    "speaker": "Speaker 1" # Default speaker, can be updated during diarization or LLM processing
                })
                logger.debug(f"[{segment.start:.2f}s - {segment.end:.2f}s]: {segment.text}")
                
            # Save raw transcript
            output_data = {
                "detected_language": detected_language,
                "language_probability": language_probability,
                "segments": transcript_segments
            }
            
            transcript_path = self.transcript_dir / "original_transcript.json"
            with open(transcript_path, "w", encoding="utf-8") as f:
                json.dump(output_data, f, ensure_ascii=False, indent=4)
                
            logger.info(f"Transcription complete. Saved {len(transcript_segments)} segments to {transcript_path}")
            
            return {
                "detected_language": detected_language,
                "segments": transcript_segments,
                "transcript_path": str(transcript_path)
            }
            
        except Exception as e:
            logger.error(f"Error during audio transcription: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to transcribe audio: {str(e)}")
