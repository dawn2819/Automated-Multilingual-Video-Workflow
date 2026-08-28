import logging
from pathlib import Path
from pydub import AudioSegment

logger = logging.getLogger("app.modules.mixer")

class AudioMixer:
    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir)
        self.audio_dir = self.project_dir / "audio"
        
    def mix(self, background_music_path: str, vocals_path: str, voice_track_path: str, segments: list, target_lang: str) -> str:
        """
        Mixes the synthetic voice track with the separated background audio and original vocals.
        Applies a 10-20% volume gain (approx -17dB) to the original vocals,
        and automatic ducking to the background music during active speech segments.
        """
        logger.info(f"Mixing background music, original vocals, and voice track for {target_lang}")
        
        bg_audio = AudioSegment.from_file(background_music_path)
        vocals_audio = AudioSegment.from_file(vocals_path)
        voice_audio = AudioSegment.from_file(voice_track_path)
        
        # Ensure they have the same frame rate and channels for clean overlay
        bg_audio = bg_audio.set_frame_rate(44100).set_channels(2)
        vocals_audio = vocals_audio.set_frame_rate(44100).set_channels(2)
        voice_audio = voice_audio.set_frame_rate(44100).set_channels(2)
        
        # 1. Apply Automatic Ducking to the separated background music
        # During speech, we lower the background music by -7.0 dB (~45% volume) to let dubbed voice be extremely clear.
        bg_normal_gain = 0.0   # Keep BGM at full volume when no speech
        bg_ducked_gain = -7.0  # Duck BGM slightly during speech
        
        # Start with the background music track at normal volume
        bg_track = bg_audio + bg_normal_gain
        
        # For each speech segment, duck the background music
        for seg in segments:
            start_ms = int(seg["start"] * 1000)
            end_ms = int(seg["end"] * 1000)
            
            if start_ms >= len(bg_track):
                continue
            end_ms = min(end_ms, len(bg_track))
            
            ducked_slice = bg_audio[start_ms:end_ms] + bg_ducked_gain
            bg_track = bg_track[:start_ms] + ducked_slice + bg_track[end_ms:]
            
        # 2. Overlay the original vocals at 10-20% volume (-17 dB)
        logger.info("Overlaying original vocals at 10-20% volume (-17dB)...")
        vocals_ducked = vocals_audio + -17.0
        bg_track = bg_track.overlay(vocals_ducked, position=0)
        
        # 3. Overlay the synthetic voice track (0dB - full volume)
        logger.info("Overlaying dubbed voice track at 100% volume...")
        mixed_audio = bg_track.overlay(voice_audio, position=0)
        
        # Save mixed audio
        output_path = self.audio_dir / f"mixed_{target_lang}.wav"
        mixed_audio.export(output_path, format="wav")
        
        logger.info(f"Audio mixing complete. Saved to: {output_path}")
        return str(output_path)
