import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List

import imageio_ffmpeg
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
JOBS_DIR = (BASE_DIR / "jobs").resolve()
JOBS_DIR.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac", ".wma", ".opus"}
MAX_UPLOAD_BYTES = 200 * 1024 * 1024  # 200 MB
JOB_ID_RE = re.compile(r"^[a-f0-9]{12}$")

STEM_META = {
    "vocals": {"label": "Vocals", "color": "#06B6D4"},
    "drums": {"label": "Drums", "color": "#8B5CF6"},
    "bass": {"label": "Bass", "color": "#10B981"},
    "guitar": {"label": "Guitar", "color": "#F59E0B"},
    "piano": {"label": "Piano", "color": "#EC4899"},
    "other": {"label": "Other", "color": "#E2E8F0"},
}

STEM_ORDER = ["vocals", "drums", "bass", "guitar", "piano", "other"]
ALLOWED_STEM_FILES = {f"{s}.wav" for s in STEM_ORDER}

app = FastAPI(title="Deconstruct Local Stem Separator")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

JOBS: Dict[str, dict] = {}
JOBS_LOCK = threading.Lock()
# Serialize Demucs runs so concurrent uploads queue safely without exhausting RAM/CPU
SEPARATION_EXECUTOR = ThreadPoolExecutor(max_workers=1)


def _validate_job_id(job_id: str) -> Path:
    if not JOB_ID_RE.match(job_id):
        raise HTTPException(status_code=400, detail="Invalid job ID")
    job_dir = (JOBS_DIR / job_id).resolve()
    if not job_dir.is_relative_to(JOBS_DIR) or job_dir == JOBS_DIR:
        raise HTTPException(status_code=400, detail="Invalid job path")
    return job_dir


def build_stem_list(job_id: str, stem_dir: Path) -> List[dict]:
    stems = []
    for stem_id in STEM_ORDER:
        wav_path = stem_dir / f"{stem_id}.wav"
        if wav_path.exists():
            meta = STEM_META.get(stem_id, {"label": stem_id.title(), "color": "#94A3B8"})
            stems.append(
                {
                    "id": stem_id,
                    "label": meta["label"],
                    "color": meta["color"],
                    "url": f"/api/stems/{job_id}/{stem_id}.wav",
                    "download_url": f"/api/download/{job_id}/{stem_id}.wav",
                }
            )
    return stems


def load_saved_jobs() -> List[dict]:
    items = []
    for job_dir in sorted(JOBS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not job_dir.is_dir():
            continue
        meta_file = job_dir / "metadata.json"
        if meta_file.exists():
            try:
                data = json.loads(meta_file.read_text(encoding="utf-8"))
                items.append(data)
            except Exception:
                continue
    return items


def run_separation_job(job_id: str, raw_input: Path, title: str, stem_count: int, fast: bool = False) -> None:
    job_dir = JOBS_DIR / job_id
    model = "htdemucs_6s" if stem_count == 6 else "htdemucs"

    def update(status: str, message: str, **extra):
        with JOBS_LOCK:
            JOBS[job_id].update({"status": status, "message": message, **extra})

    try:
        update("converting", "Converting audio to 44.1kHz WAV...")
        wav_input = job_dir / "input.wav"
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        no_window = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        conv = subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-i",
                str(raw_input),
                "-ar",
                "44100",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(wav_input),
            ],
            capture_output=True,
            text=True,
            creationflags=no_window,
        )
        if conv.returncode != 0 or not wav_input.exists():
            raise RuntimeError(f"FFmpeg conversion failed: {conv.stderr[-400:]}")

        mode_label = "Fast Mode" if fast else "High Quality"
        update(
            "separating",
            f"Separating into {stem_count} stems ({model} · {mode_label})... First run downloads model weights.",
        )

        out_root = job_dir / "separated"
        out_root.mkdir(exist_ok=True)

        env = os.environ.copy()
        env["TORCHAUDIO_USE_BACKEND_DISPATCHER"] = "1"
        demucs_cmd = [
            sys.executable,
            "-m",
            "demucs",
            "-n",
            model,
        ]
        if fast:
            demucs_cmd.extend(["--overlap", "0.08", "-j", "4"])
        demucs_cmd.extend(["-o", str(out_root), str(wav_input)])

        proc = subprocess.run(
            demucs_cmd,
            capture_output=True,
            text=True,
            env=env,
            creationflags=no_window,
        )
        if proc.returncode != 0:
            err_tail = (proc.stderr or proc.stdout or "Demucs failed")[-500:]
            raise RuntimeError(err_tail)

        stem_dir = out_root / model / "input"
        stems = build_stem_list(job_id, stem_dir)
        if not stems:
            raise RuntimeError("No output stems were generated.")

        # Clean up large intermediate input files to save disk space
        raw_input.unlink(missing_ok=True)
        wav_input.unlink(missing_ok=True)

        metadata = {
            "job_id": job_id,
            "title": title,
            "stem_count": len(stems),
            "model": model,
            "status": "done",
            "message": "Separation complete.",
            "stems": stems,
        }
        (job_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        update("done", "Separation complete.", stems=stems, stem_count=len(stems))
    except Exception as exc:
        update("error", str(exc))


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/separate")
async def separate_audio(
    file: UploadFile = File(...),
    stems: int = Form(4),
    fast: bool = Form(False),
):
    if stems not in (4, 6):
        raise HTTPException(status_code=400, detail="stems must be 4 or 6")

    original_name = Path(file.filename or "audio.mp3").name
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    job_id = uuid.uuid4().hex[:12]
    job_dir = _validate_job_id(job_id)
    job_dir.mkdir(parents=True, exist_ok=True)
    raw_input = job_dir / f"raw{ext}"

    total_bytes = 0
    try:
        with raw_input.open("wb") as f:
            while chunk := await file.read(1024 * 1024):
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="File exceeds 200 MB limit")
                f.write(chunk)
        if total_bytes == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
    except Exception:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise

    title = Path(original_name).stem or "Untitled Track"
    with JOBS_LOCK:
        JOBS[job_id] = {
            "job_id": job_id,
            "title": title,
            "stem_count": stems,
            "status": "queued",
            "message": "Queued for separation...",
            "stems": [],
        }

    SEPARATION_EXECUTOR.submit(run_separation_job, job_id, raw_input, title, stems, fast)
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job_dir = _validate_job_id(job_id)
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if job:
            return dict(job)

    meta_file = job_dir / "metadata.json"
    if meta_file.exists():
        return json.loads(meta_file.read_text(encoding="utf-8"))

    raise HTTPException(status_code=404, detail="Job not found")


@app.get("/api/library")
def get_library():
    return load_saved_jobs()


@app.delete("/api/library/{job_id}")
def delete_library_item(job_id: str):
    job_dir = _validate_job_id(job_id)
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail="Track not found")
    shutil.rmtree(job_dir, ignore_errors=True)
    with JOBS_LOCK:
        JOBS.pop(job_id, None)
    return {"deleted": job_id}


def _resolve_stem_path(job_id: str, filename: str) -> Path:
    job_dir = _validate_job_id(job_id)
    safe_name = Path(filename).name
    if safe_name not in ALLOWED_STEM_FILES:
        raise HTTPException(status_code=400, detail="Invalid stem filename")
    meta_file = job_dir / "metadata.json"
    if not meta_file.exists():
        raise HTTPException(status_code=404, detail="Track not found")
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    model = meta.get("model", "htdemucs")
    if model not in ("htdemucs", "htdemucs_6s"):
        raise HTTPException(status_code=400, detail="Invalid model metadata")
    stem_path = (job_dir / "separated" / model / "input" / safe_name).resolve()
    if not stem_path.is_relative_to(job_dir) or not stem_path.exists():
        raise HTTPException(status_code=404, detail="Stem file not found")
    return stem_path


@app.get("/api/stems/{job_id}/{filename}")
def stream_stem(job_id: str, filename: str):
    stem_path = _resolve_stem_path(job_id, filename)
    return FileResponse(stem_path, media_type="audio/wav")


@app.get("/api/download/{job_id}/{filename}")
def download_stem(job_id: str, filename: str):
    stem_path = _resolve_stem_path(job_id, filename)
    meta = json.loads((JOBS_DIR / job_id / "metadata.json").read_text(encoding="utf-8"))
    safe_title = "".join(c if c.isalnum() or c in " -_" else "_" for c in meta.get("title", "track")).strip()
    download_name = f"{safe_title} - {stem_path.stem}.wav"
    return FileResponse(stem_path, media_type="audio/wav", filename=download_name)


@app.get("/api/download-all/{job_id}")
def download_all_stems(job_id: str):
    job_dir = _validate_job_id(job_id)
    meta_file = job_dir / "metadata.json"
    if not meta_file.exists():
        raise HTTPException(status_code=404, detail="Track not found")
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    model = meta.get("model", "htdemucs")
    if model not in ("htdemucs", "htdemucs_6s"):
        raise HTTPException(status_code=400, detail="Invalid model metadata")

    safe_title = "".join(c if c.isalnum() or c in " -_" else "_" for c in meta.get("title", "track")).strip() or "track"
    zip_path = (job_dir / "stems.zip").resolve()
    if not zip_path.is_relative_to(job_dir):
        raise HTTPException(status_code=400, detail="Invalid path")

    if not zip_path.exists():
        stem_dir = (job_dir / "separated" / model / "input").resolve()
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for stem_id in STEM_ORDER:
                wav_file = stem_dir / f"{stem_id}.wav"
                if wav_file.exists():
                    zf.write(wav_file, f"{safe_title} - {stem_id}.wav")

    return FileResponse(zip_path, media_type="application/zip", filename=f"{safe_title} - stems.zip")


if __name__ == "__main__":
    import uvicorn

    if sys.stdout is None:
        sys.stdout = open(BASE_DIR / "server.log", "a", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(BASE_DIR / "server.log", "a", encoding="utf-8")

    uvicorn.run(app, host="127.0.0.1", port=8765)
