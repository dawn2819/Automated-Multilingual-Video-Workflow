import logging
from pathlib import Path

logger = logging.getLogger("app.modules.subtitle")

class SubtitleGenerator:
    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir)
        self.subtitle_dir = self.project_dir / "subtitle"
        self.subtitle_dir.mkdir(parents=True, exist_ok=True)
        
    def _format_timestamp(self, seconds: float) -> str:
        """
        Converts seconds (float) into SRT timestamp format: HH:MM:SS,mmm
        """
        # Ensure non-negative
        seconds = max(0.0, seconds)
        
        hrs = int(seconds // 3600)
        mins = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        ms = int(round((seconds % 1) * 1000))
        
        # Handle rounding overflow (e.g. 999ms rounded to 1000ms)
        if ms >= 1000:
            ms -= 1000
            secs += 1
            if secs >= 60:
                secs -= 60
                mins += 1
                if mins >= 60:
                    mins -= 60
                    hrs += 1
                    
        return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"

    def generate_srt(self, segments: list, target_lang: str) -> str:
        """
        Generates an SRT subtitle file from the segments list.
        """
        logger.info(f"Generating SRT subtitle for language: {target_lang}")
        
        srt_lines = []
        for idx, seg in enumerate(segments):
            start_str = self._format_timestamp(seg["start"])
            end_str = self._format_timestamp(seg["end"])
            text = seg["text"].strip()
            
            # SRT format:
            # Index
            # Start --> End
            # Text
            # (empty line)
            srt_lines.append(f"{idx + 1}")
            srt_lines.append(f"{start_str} --> {end_str}")
            srt_lines.append(text)
            srt_lines.append("") # Empty separator line
            
        srt_content = "\n".join(srt_lines)
        output_path = self.subtitle_dir / f"{target_lang}.srt"
        
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(srt_content)
            
        logger.info(f"Saved SRT file to: {output_path}")
        return str(output_path)
