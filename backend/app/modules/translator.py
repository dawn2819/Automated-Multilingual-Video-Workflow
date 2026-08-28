import os
import json
import logging
from pathlib import Path
import ollama
from app.config import OLLAMA_API_URL, OLLAMA_MODEL

logger = logging.getLogger("app.modules.translator")

class VideoTranslator:
    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir)
        self.transcript_dir = self.project_dir / "transcript"
        self.transcript_dir.mkdir(parents=True, exist_ok=True)
        
    def translate(self, original_transcript_path: str, target_lang: str) -> dict:
        """
        Translates the original transcript to target_lang using local Ollama LLM.
        Saves the result to transcript/translated_{target_lang}.json.
        """
        logger.info(f"Translating {original_transcript_path} to {target_lang} using Ollama model {OLLAMA_MODEL}")
        
        with open(original_transcript_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        segments = data.get("segments", [])
        source_lang = data.get("detected_language", "auto")
        
        if not segments:
            logger.warning("No segments found to translate.")
            return {"segments": []}

        # Format system prompt based on target language
        if target_lang.lower() in ["vi", "vietnamese"]:
            # Specific guidelines for extremely natural, colloquial Vietnamese translation
            system_prompt = (
                "You are a professional video localization expert and translator. "
                f"Translate the following video script segments from source language code '{source_lang}' to target language 'Vietnamese'.\n"
                "Guidelines:\n"
                "1. CRITICAL: Do NOT translate literally (word-for-word). Make the translation sound extremely natural, modern, colloquial, and engaging for a Vietnamese audience (like TikTok, Facebook Reels, or YouTube style).\n"
                "2. Pronouns (Xưng hô): Use appropriate conversational pronouns based on video context (e.g., 'mình', 'bạn', 'anh em', 'chúng ta', 'cậu', 'tớ', 'họ', 'hắn'). For instructional, tech, gaming, or general review videos, use 'mình' (for narrator) and 'anh em' or 'bạn' (for audience) to sound friendly and close.\n"
                "3. Keep the humor, punchlines, and emotional tone of the original script. Use popular Vietnamese internet slang/phrases if appropriate, but keep it clean.\n"
                "4. CRITICAL: The length of the translation MUST fit the given duration of the segment. If the duration is short, keep the translated text concise so it can be spoken in that timeframe.\n"
                "5. Output the result strictly as a valid JSON object. Do not include markdown code block formatting (like ```json) in your raw response. Just return the raw JSON string.\n"
                "Output format:\n"
                "{\n"
                '  "segments": [\n'
                '    {"index": 0, "text": "Bản dịch tiếng Việt tự nhiên ở đây"},\n'
                '    {"index": 1, "text": "..."}\n'
                '  ]\n'
                "}"
            )
        else:
            system_prompt = (
                "You are a professional video localization expert and translator. "
                f"Translate the following video script segments from source language code '{source_lang}' to target language '{target_lang}'.\n"
                "Guidelines:\n"
                "1. Do NOT translate literally (word-for-word). Make the translation sound natural, modern, and engaging for the target audience.\n"
                "2. Keep the emotion, humor, and punchlines of the original script.\n"
                "3. CRITICAL: The length of the translation MUST fit the given duration of the segment. If the duration is short, keep the translated text concise so it can be spoken in that timeframe.\n"
                "4. Output the result strictly as a valid JSON object. Do not include markdown code block formatting (like ```json) in your raw response. Just return the raw JSON string.\n"
                "Output format:\n"
                "{\n"
                '  "segments": [\n'
                '    {"index": 0, "text": "Translated text here"},\n'
                '    {"index": 1, "text": "..."}\n'
                '  ]\n'
                "}"
            )

        client = ollama.Client(host=OLLAMA_API_URL)
        
        # Verify Ollama is running and model is available
        ollama_available = False
        try:
            # Check models list to see if OLLAMA_MODEL is available
            models_list = client.list()
            raw_models = models_list.get('models', []) if hasattr(models_list, 'get') else getattr(models_list, 'models', [])
            available_models = []
            for m in raw_models:
                if hasattr(m, 'model'):
                    available_models.append(m.model)
                elif isinstance(m, dict) and 'model' in m:
                    available_models.append(m['model'])
                elif isinstance(m, dict) and 'name' in m:
                    available_models.append(m['name'])
                else:
                    available_models.append(str(m))
            logger.info(f"Available Ollama models: {available_models}")
            
            # Use a tag-less match or exact match
            model_exists = False
            for model_name in available_models:
                if OLLAMA_MODEL in model_name or model_name in OLLAMA_MODEL:
                    model_exists = True
                    break
                    
            if not model_exists:
                # Attempt to pull the model automatically to make it user-friendly
                logger.info(f"Model {OLLAMA_MODEL} not found. Attempting to pull it...")
                client.pull(OLLAMA_MODEL)
            ollama_available = True
                
        except Exception as e:
            logger.warning(f"Failed to check/pull Ollama model (is Ollama service running?): {str(e)}")
            logger.info("Falling back to Google Translate fallback for the entire video translation.")

        # Chunk the segments into batches of 15 to prevent truncation and laziness
        chunk_size = 15
        translated_segments_map = {}
        
        # Format the segments list for the LLM prompt
        segments_for_llm = [
            {"index": idx, "original_text": seg["text"], "duration": round(seg["end"] - seg["start"], 2)}
            for idx, seg in enumerate(segments)
        ]
        
        if ollama_available:
            for i in range(0, len(segments_for_llm), chunk_size):
                chunk = segments_for_llm[i:i+chunk_size]
                logger.info(f"Translating chunk {i // chunk_size + 1}/{(len(segments_for_llm) - 1) // chunk_size + 1} (indices {chunk[0]['index']} to {chunk[-1]['index']})")
                
                user_prompt = f"Here are the script segments for this chunk:\n{json.dumps(chunk, ensure_ascii=False, indent=2)}"
                
                try:
                    response = client.chat(
                        model=OLLAMA_MODEL,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt}
                        ],
                        format="json",
                        options={"temperature": 0.3}
                    )
                    
                    response_content = response['message']['content'].strip()
                    
                    # Parse JSON
                    translated_data = None
                    try:
                        translated_data = json.loads(response_content)
                    except json.JSONDecodeError:
                        logger.warning("Direct JSON parsing failed for chunk, cleaning markdown...")
                        cleaned_content = response_content
                        if cleaned_content.startswith("```"):
                            lines = cleaned_content.splitlines()
                            if lines[0].startswith("```"):
                                lines = lines[1:]
                            if lines[-1].startswith("```"):
                                lines = lines[:-1]
                            cleaned_content = "\n".join(lines).strip()
                        try:
                            translated_data = json.loads(cleaned_content)
                        except json.JSONDecodeError:
                            logger.warning("Cleaning failed, extracting brackets...")
                            start_idx = response_content.find("{")
                            end_idx = response_content.rfind("}")
                            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                                bracket_content = response_content[start_idx:end_idx + 1]
                                translated_data = json.loads(bracket_content)
                                
                    if translated_data and "segments" in translated_data:
                        for ts in translated_data["segments"]:
                            if "index" in ts and "text" in ts:
                                idx = int(ts["index"])
                                translated_segments_map[idx] = ts["text"]
                                
                except Exception as e:
                    logger.error(f"Error calling Ollama API for chunk: {str(e)}")
                    
                # For any index in the current chunk that was not translated (missed by LLM or LLM failed):
                for seg in chunk:
                    idx = seg["index"]
                    if idx not in translated_segments_map:
                        logger.info(f"Segment index {idx} missed by Ollama or chunk failed. Falling back to Google Translate...")
                        google_text = self._translate_single_google(seg["original_text"], target_lang)
                        translated_segments_map[idx] = google_text
        else:
            # If Ollama is not available at all, translate all using batch Google Translate
            logger.info("Ollama is not available. Translating all segments with Google Translate...")
            texts_to_translate = [seg["text"] for seg in segments]
            translated_texts = self._translate_batch_google(texts_to_translate, target_lang)
            for idx, text in enumerate(translated_texts):
                translated_segments_map[idx] = text

        # Map translated text back to the original segments (preserving timestamps and speakers)
        result_segments = []
        for idx, orig_seg in enumerate(segments):
            translated_text = translated_segments_map.get(idx)
            if not translated_text:
                # Safe fallback to Google Translate if somehow still missing
                logger.warning(f"Segment index {idx} still missing from map! Performing emergency single Google Translate.")
                translated_text = self._translate_single_google(orig_seg["text"], target_lang)
                
            result_segments.append({
                "start": orig_seg["start"],
                "end": orig_seg["end"],
                "text": translated_text,
                "speaker": orig_seg["speaker"]
            })
            
        output_result = {
            "detected_language": source_lang,
            "target_language": target_lang,
            "segments": result_segments
        }
        
        translated_path = self.transcript_dir / f"translated_{target_lang}.json"
        with open(translated_path, "w", encoding="utf-8") as f:
            json.dump(output_result, f, ensure_ascii=False, indent=4)
            
        logger.info(f"Translation complete. Saved translated transcript to {translated_path}")
        return {
            "target_language": target_lang,
            "segments": result_segments,
            "translated_path": str(translated_path)
        }

    def _fallback_translate(self, segments: list, target_lang: str) -> dict:
        """
        Fallback translator in case Ollama is not running or fails.
        Attempts to translate using the free Google Translate API.
        If that fails (e.g. offline), falls back to prepending language code tags.
        """
        logger.info("Ollama unavailable. Attempting translation using Google Translate API fallback...")
        
        texts_to_translate = [seg["text"] for seg in segments]
        
        try:
            translated_texts = self._translate_batch_google(texts_to_translate, target_lang)
        except Exception as e:
            logger.warning(f"Google Translate API fallback failed: {str(e)}. Falling back to local offline mock.")
            translated_texts = [f"[{target_lang.upper()}] {t}" for t in texts_to_translate]
            
        result_segments = []
        for idx, seg in enumerate(segments):
            result_segments.append({
                "start": seg["start"],
                "end": seg["end"],
                "text": translated_texts[idx],
                "speaker": seg["speaker"]
            })
            
        output_result = {
            "detected_language": "auto",
            "target_language": target_lang,
            "segments": result_segments,
            "note": "Translated via free Google Translate web API fallback."
        }
        
        translated_path = self.transcript_dir / f"translated_{target_lang}.json"
        with open(translated_path, "w", encoding="utf-8") as f:
            json.dump(output_result, f, ensure_ascii=False, indent=4)
            
        logger.info(f"Fallback translation complete. Saved to {translated_path}")
        return {
            "target_language": target_lang,
            "segments": result_segments,
            "translated_path": str(translated_path)
        }

    def _translate_single_google(self, text: str, target_lang: str) -> str:
        import httpx
        import urllib.parse
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl={target_lang}&dt=t&q={urllib.parse.quote(text)}"
        try:
            response = httpx.get(url, timeout=10.0)
            if response.status_code == 200:
                data = response.json()
                if data and len(data) > 0 and data[0]:
                    translated_sentences = []
                    for item in data[0]:
                        if item and len(item) > 0 and item[0]:
                            translated_sentences.append(item[0])
                    return "".join(translated_sentences).strip()
        except Exception as e:
            logger.warning(f"Google translate single failed for text '{text}': {e}")
        return f"[{target_lang.upper()}] {text}"

    def _translate_batch_google(self, texts: list, target_lang: str) -> list:
        results = []
        chunk = []
        chunk_len = 0
        
        for text in texts:
            if chunk_len + len(text) > 1500 and chunk:
                results.extend(self._translate_chunk_google(chunk, target_lang))
                chunk = []
                chunk_len = 0
            chunk.append(text)
            chunk_len += len(text) + 1
            
        if chunk:
            results.extend(self._translate_chunk_google(chunk, target_lang))
            
        return results

    def _translate_chunk_google(self, texts: list, target_lang: str) -> list:
        import httpx
        import urllib.parse
        
        joined_text = "\n".join(texts)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl={target_lang}&dt=t&q={urllib.parse.quote(joined_text)}"
        try:
            response = httpx.get(url, timeout=15.0)
            if response.status_code == 200:
                data = response.json()
                translated_sentences = []
                if data and len(data) > 0 and data[0]:
                    for item in data[0]:
                        if item and len(item) > 0 and item[0]:
                            translated_sentences.append(item[0])
                full_translated = "".join(translated_sentences)
                translated_lines = [line.strip() for line in full_translated.split("\n") if line.strip()]
                
                # Check if counts match
                if len(translated_lines) == len(texts):
                    return translated_lines
                    
                # If mismatch, fallback to individual translates in this chunk
                logger.warning(f"Google translate batch count mismatch: expected {len(texts)}, got {len(translated_lines)}. Falling back to single translations.")
                return [self._translate_single_google(t, target_lang) for t in texts]
        except Exception as e:
            logger.warning(f"Google Translate chunk failed: {str(e)}")
            
        return [self._translate_single_google(t, target_lang) for t in texts]
