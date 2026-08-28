import os
import json
import logging
from pathlib import Path
import yt_dlp

logger = logging.getLogger("app.modules.collector")

class VideoCollector:
    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir)
        self.source_dir = self.project_dir / "source"
        self.source_dir.mkdir(parents=True, exist_ok=True)
        
    def download(self, url: str, douyin_cookie: str = "", user_agent: str = "") -> dict:
        """
        Downloads a video from the given URL and extracts its metadata.
        Returns a dict with paths and metadata information.
        """
        # Clean and rewrite Douyin URLs with modal_id parameters
        if "douyin.com" in url:
            import urllib.parse as urlparse
            parsed = urlparse.urlparse(url)
            query_params = urlparse.parse_qs(parsed.query)
            if "modal_id" in query_params:
                video_id = query_params["modal_id"][0]
                url = f"https://www.douyin.com/video/{video_id}"
                logger.info(f"Rewrote Douyin query URL to standard video URL: {url}")

        output_tmpl = str(self.source_dir / "original.%(ext)s")
        logger.info(f"Starting download for URL: {url}")

        ydl_opts = {
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'outtmpl': output_tmpl,
            'merge_output_format': 'mp4',
            'quiet': False,
            'no_warnings': False,
        }

        # Set user agent if provided
        if user_agent:
            ydl_opts['http_headers'] = ydl_opts.get('http_headers', {})
            ydl_opts['http_headers']['User-Agent'] = user_agent

        # Handle cookies for anti-bot protection (e.g. Douyin)
        from app.config import STORAGE_DIR
        cookies_txt_path = STORAGE_DIR / "cookies.txt"
        
        if douyin_cookie:
            logger.info("Using custom Douyin cookie string from request - converting to temporary Netscape cookie file")
            temp_cookie_path = self.project_dir / "temp_cookies.txt"
            try:
                with open(temp_cookie_path, "w", encoding="utf-8") as f:
                    f.write("# Netscape HTTP Cookie File\n")
                    f.write("# Generated from request cookies\n\n")
                    for pair in douyin_cookie.split(";"):
                        pair = pair.strip()
                        if not pair or "=" not in pair:
                            continue
                        # Split only on first '='
                        parts = pair.split("=", 1)
                        if len(parts) == 2:
                            name, value = parts
                            # Format: domain, flag, path, secure, expiration, name, value
                            f.write(f".douyin.com\tTRUE\t/\tTRUE\t2147483647\t{name}\t{value}\n")
                ydl_opts['cookiefile'] = str(temp_cookie_path)
                logger.info(f"Successfully configured cookiefile: {temp_cookie_path}")
            except Exception as e:
                logger.error(f"Failed to write temporary cookie file: {e}")
        elif cookies_txt_path.exists():
            logger.info(f"Loading cookies from file: {cookies_txt_path}")
            ydl_opts['cookiefile'] = str(cookies_txt_path)
        else:
            # Try to auto-extract from browser
            for browser in ['chrome', 'edge', 'firefox', 'opera', 'brave']:
                try:
                    logger.info(f"Attempting to read cookies from browser: {browser}")
                    with yt_dlp.YoutubeDL({'cookiesfrombrowser': (browser,), 'quiet': True}) as ydl:
                        ydl.cookiejar
                    ydl_opts['cookiesfrombrowser'] = (browser,)
                    logger.info(f"Successfully configured cookies from browser: {browser}")
                    break
                except Exception as e:
                    logger.debug(f"Could not load cookies from browser {browser}: {e}")

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # Extract metadata first
                info = ydl.extract_info(url, download=True)
                
                # Check for merged files or standard output extension
                # Usually yt-dlp outputs 'original.mp4' due to outtmpl and merge options
                video_ext = info.get('ext', 'mp4')
                video_path = self.source_dir / f"original.{video_ext}"
                
                # If extension is not mp4, let's rename or check
                if not video_path.exists():
                    # Fallback to check if a file named original.mp4 exists
                    alt_path = self.source_dir / "original.mp4"
                    if alt_path.exists():
                        video_path = alt_path
                    else:
                        # Find any original.* file in the source directory
                        files = list(self.source_dir.glob("original.*"))
                        if files:
                            video_path = files[0]
                        else:
                            raise FileNotFoundError("Could not locate the downloaded video file.")
                
                metadata = {
                    "title": info.get("title", "Unknown Title"),
                    "author": info.get("uploader", info.get("author", "Unknown Author")),
                    "duration": info.get("duration", 0),
                    "description": info.get("description", ""),
                    "thumbnail": info.get("thumbnail", ""),
                    "platform": info.get("extractor_key", "unknown"),
                    "original_url": url
                }
                
                # Save metadata as JSON
                metadata_path = self.source_dir / "metadata.json"
                with open(metadata_path, "w", encoding="utf-8") as f:
                    json.dump(metadata, f, ensure_ascii=False, indent=4)
                    
                logger.info(f"Download complete: {video_path}")
                
                return {
                    "video_path": str(video_path),
                    "metadata": metadata,
                    "metadata_path": str(metadata_path)
                }
                
        except Exception as e:
            err_msg = str(e)
            logger.error(f"Error downloading video from {url}: {err_msg}", exc_info=True)
            
            # Catch cookie error and provide actionable advice
            if "cookies" in err_msg.lower() or "logged in" in err_msg.lower():
                raise RuntimeError(
                    "Douyin yêu cầu cookies để tải video. Vui lòng tải tiện ích mở rộng xuất cookies "
                    "(ví dụ: 'Get cookies.txt LOCALLY' trên Chrome/Edge), truy cập douyin.com, xuất file "
                    "và lưu vào thư mục 'storage/cookies.txt' của dự án, sau đó thử lại."
                )
            raise RuntimeError(f"Failed to download video: {err_msg}")
