"""Tinig Studio web server. Start with:  python -m server.main"""
import shutil
import threading
import webbrowser
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, jobs, store, studio
from .engines.models import MODELS, device_info

app = FastAPI(title="Tinig Studio")


def _save_upload(upload: UploadFile) -> str:
    suffix = Path(upload.filename or "upload").suffix.lower() or ".bin"
    dest = config.UPLOADS_DIR / f"{store.new_id('up')}{suffix}"
    with dest.open("wb") as f:
        shutil.copyfileobj(upload.file, f)
    return str(dest)


# ------------------------------------------------------------------ status
@app.get("/api/status")
def status():
    return {"device": device_info(), "loaded": MODELS.loaded(), "mock": config.MOCK,
            "languages": config.LANGUAGES, "starter_voices": len(studio.STARTER_VOICES)}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    j = jobs.get(job_id)
    if not j:
        raise HTTPException(404, "Job not found")
    return j


@app.post("/api/jobs/{job_id}/cancel")
def job_cancel(job_id: str):
    if not jobs.cancel(job_id):
        raise HTTPException(404, "Job not found")
    return jobs.get(job_id)


# ------------------------------------------------------------------ speech
class SpeechRequest(BaseModel):
    text: str
    voice_id: str | None = None
    style: str = ""
    speed: float = 1.0
    quality: str = "balanced"
    guidance: float = 2.0
    closest: bool = True


@app.post("/api/speech")
def speech(req: SpeechRequest):
    if not req.text.strip():
        raise HTTPException(400, "Write some text first.")
    return jobs.submit("speech", studio.generate_speech, req.text, req.voice_id, req.style,
                       max(0.7, min(1.3, req.speed)), req.quality,
                       max(1.0, min(3.0, req.guidance)), req.closest)


@app.get("/api/history")
def history():
    return store.list_history()


@app.delete("/api/history/{item_id}")
def history_delete(item_id: str):
    return {"deleted": store.delete_history(item_id)}


# ------------------------------------------------------------------ voices
@app.get("/api/voices")
def voices():
    return store.list_voices()


class VoiceUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


@app.patch("/api/voices/{voice_id}")
def voice_update(voice_id: str, req: VoiceUpdate):
    v = store.update_voice(voice_id, name=req.name, description=req.description)
    if not v:
        raise HTTPException(404, "Voice not found")
    return v


@app.delete("/api/voices/{voice_id}")
def voice_delete(voice_id: str):
    return {"deleted": store.delete_voice(voice_id)}


@app.post("/api/voices/clone")
def voice_clone(file: UploadFile = File(...), name: str = Form(...), transcript: str = Form(""),
                language: str = Form("en"), clean: bool = Form(True), consent: bool = Form(False),
                description: str = Form("")):
    if not consent:
        raise HTTPException(400, "Confirm that this is your voice or that you have the speaker's permission.")
    path = _save_upload(file)
    return jobs.submit("clone", studio.clone_voice, path, name, transcript, language, clean, description)


class DesignRequest(BaseModel):
    description: str
    text: str = ""
    language: str = "en"
    count: int = 3


@app.post("/api/voices/design")
def voice_design(req: DesignRequest):
    return jobs.submit("design", studio.design_previews, req.description, req.text,
                       req.count, req.language)


class DesignSave(BaseModel):
    preview_id: str
    name: str


@app.post("/api/voices/design/save")
def voice_design_save(req: DesignSave):
    try:
        return studio.save_designed_voice(req.preview_id, req.name)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/voices/starter")
def voice_starter():
    return jobs.submit("starter", studio.create_starter_voices)


# ------------------------------------------------------------------ transcription
@app.post("/api/transcribe")
def transcribe(file: UploadFile = File(...), language: str = Form("")):
    path = _save_upload(file)
    return jobs.submit("transcribe", studio.transcribe_file, path, language or None,
                       file.filename or "audio")


# ------------------------------------------------------------------ dubbing
@app.post("/api/dub")
def dub_start(file: UploadFile = File(...), source: str = Form(""), target: str = Form(...)):
    path = _save_upload(file)
    return jobs.submit("dub_prepare", studio.dub_prepare, path, file.filename or "media",
                       source or None, target)


@app.get("/api/dub/{pid}")
def dub_get(pid: str):
    try:
        return studio.load_project(pid)
    except ValueError as e:
        raise HTTPException(404, str(e))


class DubRender(BaseModel):
    segments: list[dict] | None = None
    voice_id: str | None = None
    original_volume: float = 0.12
    quality: str = "balanced"


@app.post("/api/dub/{pid}/render")
def dub_render(pid: str, req: DubRender):
    return jobs.submit("dub_render", studio.dub_render, pid, req.segments, req.voice_id,
                       max(0.0, min(1.0, req.original_volume)), req.quality)


# ------------------------------------------------------------------ files and page
app.mount("/data", StaticFiles(directory=config.DATA), name="data")
app.mount("/assets", StaticFiles(directory=config.WEB_DIR), name="assets")


@app.get("/")
def index():
    return FileResponse(config.WEB_DIR / "index.html")


def run():
    import uvicorn
    url = f"http://{config.HOST}:{config.PORT}"
    info = device_info()
    print("\n  Tinig Studio")
    print(f"  Graphics card: {info['gpu']}" + (f" ({info['vram_gb']} GB)" if info["vram_gb"] else ""))
    if not info["ok"] and not config.MOCK:
        print("  Note: VoxCPM2 wants an NVIDIA card with 8 GB or more. It will still try, but may be slow or run out of memory.")
    print(f"  Open {url} in your browser. Keep this window open while you use the app.\n")
    if not config.MOCK:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="warning")


if __name__ == "__main__":
    run()
