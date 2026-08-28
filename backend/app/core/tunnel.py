import os
import sys
import subprocess
import logging
import threading
import urllib.request
import re
import time
import webbrowser
from pathlib import Path

logger = logging.getLogger("app.core.tunnel")

class CloudflareTunnel:
    def __init__(self, port: int = 8000):
        from app.config import STORAGE_DIR
        self.port = port
        self.bin_dir = STORAGE_DIR / "bin"
        self.bin_dir.mkdir(parents=True, exist_ok=True)
        self.cloudflared_path = self.bin_dir / "cloudflared.exe"
        self.public_url = None
        self.process = None
        
    def start(self):
        """Starts the tunnel in a background thread."""
        thread = threading.Thread(target=self._run_tunnel, daemon=True)
        thread.start()
        
    def _run_tunnel(self):
        # 1. Download cloudflared if missing
        if not self.cloudflared_path.exists():
            url = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
            logger.info(f"cloudflared.exe not found. Downloading from {url}...")
            try:
                # Use a custom User-Agent to avoid issues
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req) as response:
                    with open(self.cloudflared_path, "wb") as f:
                        f.write(response.read())
                logger.info(f"Downloaded cloudflared.exe successfully to {self.cloudflared_path}")
            except Exception as e:
                logger.error(f"Failed to download cloudflared: {e}")
                return
                
        # 2. Run tunnel
        # cloudflared tunnel --url http://127.0.0.1:8000
        cmd = [
            str(self.cloudflared_path), "tunnel",
            "--url", f"http://127.0.0.1:{self.port}"
        ]
        
        logger.info(f"Starting Cloudflare tunnel: {' '.join(cmd)}")
        try:
            # cloudflared writes logs to stderr
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            
            # Read stderr line by line to extract the URL
            url_pattern = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
            
            for line in iter(self.process.stderr.readline, ''):
                if not line:
                    break
                logger.info(f"[cloudflared] {line.strip()}")
                
                # Check for URL
                match = url_pattern.search(line)
                if match:
                    self.public_url = match.group(0)
                    self._on_url_ready(self.public_url)
                    
            self.process.wait()
            logger.info("Cloudflare tunnel process terminated.")
        except Exception as e:
            logger.error(f"Error running Cloudflare tunnel: {e}")
            
    def _on_url_ready(self, url: str):
        logger.info("==================================================")
        logger.info("   ĐÃ THIẾT LẬP MIỀN TRUY CẬP MIỄN PHÍ THÀNH CÔNG")
        logger.info(f"   Đường dẫn công khai: {url}")
        logger.info("   Bạn có thể dùng link này trên điện thoại hoặc các máy khác.")
        logger.info("==================================================")
        
        # Save URL to a text file for reference
        from app.config import STORAGE_DIR
        try:
            with open(STORAGE_DIR / "public_url.txt", "w", encoding="utf-8") as f:
                f.write(url)
        except Exception:
            pass
            
        # Copy to clipboard if on Windows using ctypes or subprocess
        try:
            subprocess.run("clip", input=url, text=True, check=True)
            logger.info("[+] Đã copy link miền miễn phí vào Clipboard!")
        except Exception:
            pass
            
        # Open in default browser after 1 second delay
        threading.Thread(target=lambda: (time.sleep(1), webbrowser.open(url)), daemon=True).start()
        
    def stop(self):
        if self.process:
            self.process.terminate()
            logger.info("Stopping Cloudflare tunnel...")


class NgrokTunnel:
    def __init__(self, authtoken: str, domain: str, port: int = 8000):
        from app.config import STORAGE_DIR
        self.port = port
        self.authtoken = authtoken
        self.domain = domain
        self.bin_dir = STORAGE_DIR / "bin"
        self.bin_dir.mkdir(parents=True, exist_ok=True)
        self.ngrok_path = self.bin_dir / "ngrok.exe"
        self.public_url = f"https://{domain}" if domain else None
        self.process = None

    def start(self):
        """Starts the tunnel in a background thread."""
        thread = threading.Thread(target=self._run_tunnel, daemon=True)
        thread.start()

    def _run_tunnel(self):
        # 1. Download ngrok if missing
        if not self.ngrok_path.exists():
            url = "https://bin.equinox.io/c/bNyj1mQeCcV/ngrok-v3-stable-windows-amd64.zip"
            logger.info(f"ngrok.exe not found. Downloading from {url}...")
            try:
                import zipfile
                import io
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req) as response:
                    zip_data = response.read()
                with zipfile.ZipFile(io.BytesIO(zip_data)) as zip_ref:
                    zip_ref.extract("ngrok.exe", path=self.bin_dir)
                logger.info(f"Downloaded and extracted ngrok.exe successfully to {self.ngrok_path}")
            except Exception as e:
                logger.error(f"Failed to download/extract ngrok: {e}")
                return

        # Kill any orphaned ngrok processes first to avoid port/domain conflict
        if os.name == 'nt':
            try:
                subprocess.run(["taskkill", "/f", "/im", "ngrok.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                logger.info("Cleaned up any orphaned ngrok processes.")
            except Exception:
                pass

        # 2. Run tunnel
        cmd = [
            str(self.ngrok_path), "http", str(self.port),
            "--url", self.public_url,
            "--authtoken", self.authtoken
        ]
        
        logger.info(f"Starting Ngrok tunnel: {' '.join(cmd[:-2])} --authtoken *****")
        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            
            self._on_url_ready(self.public_url)
            
            # Keep reading output to prevent buffer overflow and log messages
            for line in iter(self.process.stdout.readline, ''):
                if not line:
                    break
                logger.info(f"[ngrok] {line.strip()}")
                
            self.process.wait()
            logger.info("Ngrok tunnel process terminated.")
        except Exception as e:
            logger.error(f"Error running Ngrok tunnel: {e}")

    def _on_url_ready(self, url: str):
        logger.info("==================================================")
        logger.info("   ĐÃ THIẾT LẬP MIỀN CỐ ĐỊNH NGROK THÀNH CÔNG")
        logger.info(f"   Đường dẫn công khai: {url}")
        logger.info("   Bạn có thể dùng link này trên điện thoại hoặc các máy khác.")
        logger.info("==================================================")
        
        # Save URL to a text file for reference
        from app.config import STORAGE_DIR
        try:
            with open(STORAGE_DIR / "public_url.txt", "w", encoding="utf-8") as f:
                f.write(url)
        except Exception:
            pass
            
        # Copy to clipboard if on Windows
        try:
            subprocess.run("clip", input=url, text=True, check=True)
            logger.info("[+] Đã copy link miền cố định vào Clipboard!")
        except Exception:
            pass
            
        # Open in default browser after 1 second delay
        import time
        import webbrowser
        threading.Thread(target=lambda: (time.sleep(1), webbrowser.open(url)), daemon=True).start()

    def stop(self):
        if self.process:
            self.process.terminate()
            logger.info("Stopping Ngrok tunnel...")
