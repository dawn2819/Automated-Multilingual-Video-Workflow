import os
import sys
import ctypes
from pathlib import Path

# Resolve Windows DLL loading conflicts for cuDNN (ctranslate2 vs PyTorch)
if os.name == 'nt':
    import site
    for site_dir in site.getsitepackages():
        torch_lib = Path(site_dir) / "torch" / "lib"
        if torch_lib.exists():
            # Add to DLL search path
            os.add_dll_directory(str(torch_lib))
            os.environ["PATH"] = str(torch_lib) + os.pathsep + os.environ.get("PATH", "")
            
            # Preload cuDNN DLLs from PyTorch to ensure they take precedence in the process space
            dlls_to_preload = [
                "cudnn64_9.dll",
                "cudnn_ops64_9.dll",
                "cudnn_cnn64_9.dll",
                "cudnn_adv64_9.dll",
                "cudnn_graph64_9.dll",
                "cudnn_heuristic64_9.dll",
                "cudnn_engines_precompiled64_9.dll",
                "cudnn_engines_runtime_compiled64_9.dll",
            ]
            for dll in dlls_to_preload:
                dll_path = torch_lib / dll
                if dll_path.exists():
                    try:
                        ctypes.CDLL(str(dll_path))
                    except Exception:
                        pass
            break

import json
import time
import logging
import threading
from pathlib import Path
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import ollama

from app.config import (
    OLLAMA_API_URL, OLLAMA_MODEL, PROJECTS_DIR, BASE_DIR
)
from app.core.pipeline import LocalizationPipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(BASE_DIR / "app.log", encoding="utf-8")
    ]
)
logger = logging.getLogger("app.main")

app = FastAPI(title="AI Media Localization Factory API", version="1.0.0")

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    logger.info("Server starting up...")
    try:
        from app.config import TUNNEL_SERVICE, NGROK_AUTHTOKEN, NGROK_DOMAIN
        from app.core.tunnel import CloudflareTunnel, NgrokTunnel
        
        tunnel = None
        if TUNNEL_SERVICE == "ngrok":
            if NGROK_AUTHTOKEN and NGROK_DOMAIN:
                logger.info("Configuring Ngrok Tunnel...")
                tunnel = NgrokTunnel(authtoken=NGROK_AUTHTOKEN, domain=NGROK_DOMAIN, port=8000)
            else:
                logger.warning("[WARNING] NGROK_AUTHTOKEN or NGROK_DOMAIN not configured. Falling back to Cloudflare Tunnel...")
                tunnel = CloudflareTunnel(port=8000)
        else:
            logger.info("Configuring Cloudflare Quick Tunnel...")
            tunnel = CloudflareTunnel(port=8000)
            
        tunnel.start()
        app.state.tunnel = tunnel
    except Exception as e:
        logger.error(f"Failed to start tunnel: {e}")

@app.on_event("shutdown")
def on_shutdown():
    logger.info("Server shutting down...")
    if hasattr(app.state, "tunnel") and app.state.tunnel:
        try:
            app.state.tunnel.stop()
        except Exception:
            pass

# API Request model
class LocalizeRequest(BaseModel):
    url: str
    target_lang: str = "vi"
    gender: str = "female"
    burn_subtitles: bool = True
    mirror_video: bool = False
    ollama_model: str | None = None
    tts_engine: str = "chattts"
    chattts_seed: int = 2222
    douyin_cookie: str = ""

def run_pipeline_in_background(project_id: str, url: str, target_lang: str, gender: str, burn_subtitles: bool, mirror_video: bool, ollama_model: str, tts_engine: str = "chattts", chattts_seed: int = 2222, douyin_cookie: str = "", user_agent: str = ""):
    """
    Background worker thread to execute the pipeline.
    """
    # Override Ollama model for this run if specified
    if ollama_model:
        os.environ["OLLAMA_MODEL"] = ollama_model
        
    pipeline = LocalizationPipeline(project_id)
    pipeline.run(url, target_lang, gender, burn_subtitles, mirror_video, tts_engine, chattts_seed, douyin_cookie, user_agent)

from fastapi import Header

@app.post("/api/localize")
def start_localization(request: LocalizeRequest, background_tasks: BackgroundTasks, user_agent: str = Header(None)):
    """
    Starts the video localization pipeline for the given URL.
    Returns the project ID.
    """
    if not request.url:
        raise HTTPException(status_code=400, detail="URL cannot be empty")
        
    logger.info("==================================================")
    logger.info("  NHẬN YÊU CẦU BẢN ĐỊA HÓA VIDEO (API)")
    logger.info(f"  URL: {request.url}")
    logger.info(f"  Ngôn ngữ đích: {request.target_lang}")
    logger.info(f"  Giọng đọc: {request.gender}")
    logger.info(f"  Nhúng phụ đề: {request.burn_subtitles}")
    logger.info(f"  Đảo gương video: {request.mirror_video}")
    logger.info(f"  Mô hình Ollama: {request.ollama_model}")
    logger.info(f"  TTS Engine: {request.tts_engine}")
    logger.info(f"  ChatTTS Seed: {request.chattts_seed}")
    if request.douyin_cookie:
        logger.info(f"  Douyin Cookie: [CONFIGURED]")
    if user_agent:
        logger.info(f"  Client User-Agent: {user_agent}")
    logger.info("==================================================")

    # Generate unique project ID
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    project_id = f"proj_{timestamp}"

    
    # Run the pipeline in a background task
    background_tasks.add_task(
        run_pipeline_in_background,
        project_id,
        request.url,
        request.target_lang,
        request.gender,
        request.burn_subtitles,
        request.mirror_video,
        request.ollama_model,
        request.tts_engine,
        request.chattts_seed,
        request.douyin_cookie,
        user_agent
    )
    
    return {
        "project_id": project_id,
        "message": "Localization process started in the background.",
        "status_url": f"/api/projects/{project_id}/status"
    }

@app.get("/api/projects/{project_id}/status")
def get_project_status(project_id: str):
    """
    Returns the current status and progress of the localization project.
    """
    pipeline = LocalizationPipeline(project_id)
    status_data = pipeline.get_status()
    if status_data["status"] == "unknown":
        raise HTTPException(status_code=404, detail="Project not found")
    return status_data

@app.get("/api/projects/{project_id}/video")
def get_project_video(project_id: str):
    """
    Serves the completed localized video file.
    """
    project_dir = PROJECTS_DIR / project_id
    status_file = project_dir / "status.json"
    
    if not status_file.exists():
        raise HTTPException(status_code=404, detail="Project not found")
        
    with open(status_file, "r", encoding="utf-8") as f:
        status_data = json.load(f)
        
    if status_data.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Video rendering is not completed yet")
        
    result = status_data.get("result", {})
    target_lang = status_data.get("target_language", "vi")
    video_path = project_dir / "render" / f"final_{target_lang}.mp4"
    
    # Fallback to look up any final_*.mp4
    if not video_path.exists():
        videos = list((project_dir / "render").glob("final_*.mp4"))
        if videos:
            video_path = videos[0]
        else:
            raise HTTPException(status_code=404, detail="Video file not found on disk")
            
    return FileResponse(str(video_path), media_type="video/mp4", filename=video_path.name)

@app.get("/api/projects/{project_id}/original-video")
def get_original_video(project_id: str):
    """
    Serves the original downloaded video.
    """
    project_dir = PROJECTS_DIR / project_id
    video_path = project_dir / "source" / "original.mp4"
    
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Original video file not found")
        
    return FileResponse(str(video_path), media_type="video/mp4", filename="original.mp4")

@app.get("/api/projects")
def list_projects():
    """
    Lists all projects that have been processed or are in progress.
    """
    projects = []
    if PROJECTS_DIR.exists():
        for p_dir in PROJECTS_DIR.iterdir():
            if p_dir.is_dir():
                status_file = p_dir / "status.json"
                if status_file.exists():
                    try:
                        with open(status_file, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            # Add project_id and name
                            data["project_id"] = p_dir.name
                            projects.append(data)
                    except Exception:
                        pass
                        
    # Sort projects by updated_at descending (newest first)
    projects.sort(key=lambda x: x.get("updated_at", 0), reverse=True)
    return projects

@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str):
    """
    Deletes the project directory and all its files from storage.
    """
    import shutil
    project_dir = PROJECTS_DIR / project_id
    if not project_dir.exists():
        raise HTTPException(status_code=404, detail="Project not found")
        
    try:
        shutil.rmtree(project_dir)
        logger.info(f"Successfully deleted project folder: {project_dir}")
        return {"status": "success", "message": f"Project {project_id} deleted successfully."}
    except Exception as e:
        logger.error(f"Failed to delete project folder {project_dir}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to delete project files: {str(e)}")

@app.get("/api/models")
def get_ollama_models():
    """
    Lists available local models running in the Ollama service.
    """
    try:
        client = ollama.Client(host=OLLAMA_API_URL)
        models_list = client.list()

        raw_models = models_list.get('models', []) if hasattr(models_list, 'get') else getattr(models_list, 'models', [])
        models = []
        for m in raw_models:
            if hasattr(m, 'model'):
                models.append(m.model)
            elif isinstance(m, dict) and 'model' in m:
                models.append(m['model'])
            elif isinstance(m, dict) and 'name' in m:
                models.append(m['name'])
            else:
                models.append(str(m))
        return {
            "status": "connected",
            "models": models,
            "default_model": OLLAMA_MODEL
        }

    except Exception as e:
        logger.warning(f"Failed to query Ollama models: {str(e)}")
        return {
            "status": "disconnected",
            "models": [],
            "error": "Ollama service is not running or not reachable."
        }

# Mount Frontend static files
frontend_dir = BASE_DIR / "frontend"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")
    logger.info(f"Mounted frontend directory: {frontend_dir}")
else:
    logger.warning(f"Frontend directory not found at: {frontend_dir}. APIs will work but static UI will not be served.")

