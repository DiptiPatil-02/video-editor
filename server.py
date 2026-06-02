import os
import uuid
import subprocess
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, Response, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from database import DatabaseManager

import threading
import re
from contextlib import asynccontextmanager

# ── Global Job State ──────────────────────────────────────────
active_jobs = set()
lock = threading.Lock()

@asynccontextmanager
async def lifespan(app):
    """Auto-create all DB tables on startup."""
    try:
        DatabaseManager.init_db()
        print("[DB] Schema initialized successfully.")
    except Exception as e:
        print(f"[DB] Schema init warning: {e}")
    yield

app = FastAPI(lifespan=lifespan)

# Enable CORS for React dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Request Logger Middleware ─────────────────────────────────
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request as StarletteRequest
import time

class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: StarletteRequest, call_next):
        start = time.time()
        print(f"[API] {request.method} {request.url.path}")
        response = await call_next(request)
        elapsed = round((time.time() - start) * 1000)
        print(f"[API] {request.method} {request.url.path} -> {response.status_code} ({elapsed}ms)")
        return response

app.add_middleware(LoggingMiddleware)

# Directories
BASE_DIR = Path(__file__).parent
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
INPUT_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# Mount outputs so they are accessible via URL
app.mount("/output", StaticFiles(directory=str(OUTPUT_DIR)), name="output")

@app.post("/upload")
async def upload_video(background_tasks: BackgroundTasks, video: UploadFile = File(...), projectId: str = None):
    try:
        # 1. Preserve original name
        original_name = video.filename
        
        # 2. Sanitize for physical storage
        clean_stem = re.sub(r'[^a-zA-Z0-9._-]', '_', Path(original_name).stem)
        extension = Path(original_name).suffix
        
        # 3. Generate UNIQUE physical name
        unique_id = uuid.uuid4().hex[:8]
        safe_name = f"{clean_stem}_{unique_id}{extension}"
        file_path = INPUT_DIR / safe_name
        
        print(f"Uploading: {original_name} -> {safe_name}")
        
        with open(file_path, "wb") as buffer:
            while content := await video.read(1024 * 1024):
                buffer.write(content)
        
        # 4. Trigger analysis with original name context and project association
        background_tasks.add_task(run_analysis_only, str(file_path), original_name, projectId)
                
        return {"status": "uploaded", "filename": safe_name, "originalName": original_name}
    except Exception as e:
        print(f"UPLOAD ERROR for {video.filename}: {e}")
        return {"status": "error", "message": str(e)}, 500

def run_analysis_only(file_path: str, original_filename: str, project_id: str = None):
    """Run main.py in analysis mode for a single file."""
    try:
        print(f"AUTO-ANALYSIS START: {file_path} (Project: {project_id})")
        # Pass original_filename to main.py via --display_name
        cmd = ["python", "main.py", "--input", file_path, "--display_name", original_filename]
        if project_id:
            cmd.extend(["--project_id", project_id])
        
        subprocess.run(cmd, check=True)
        print(f"AUTO-ANALYSIS COMPLETE: {file_path}")
    except Exception as e:
        print(f"Auto-Analysis Error: {e}")

@app.post("/generate")
async def generate_reel(background_tasks: BackgroundTasks, payload: dict = None):
    print(f"[GENERATE] Incoming generate request: {payload}")
    # Unique project ID for this master reel generation
    project_id = (payload or {}).get("projectId") or str(uuid.uuid4())
    project_name = f"AI Highlight Reel - {uuid.uuid4().hex[:6]}"
    unique_output = f"final_render_{project_id[:8]}.mp4"
    
    # 1. Prevent duplicate processing
    with lock:
        if project_id in active_jobs:
            return {"status": "processing", "jobId": project_id, "message": "Pipeline already active"}

    # 2. Register project FIRST so /status polling finds it immediately
    try:
        DatabaseManager.execute_query(
            "INSERT INTO projects (id, name, status, output_file) VALUES (%s, %s, %s, %s) ON CONFLICT (id) DO NOTHING",
            (project_id, project_name, "processing", unique_output)
        )
    except Exception as e:
        print(f"Project Registry Warning: {e}")

    # 3. Trigger full main.py with unique filename
    background_tasks.add_task(run_pipeline, project_id, unique_output)
    return {"jobId": project_id, "projectId": project_id, "name": project_name}

@app.get("/stats")
async def get_stats():
    """Fetch global dashboard stats from Supabase — resilient to missing tables."""
    total_videos = 0
    completed_reels = 0
    avg_score = 0
    
    try:
        total_videos = DatabaseManager.execute_query("SELECT COUNT(*) FROM videos", fetch=True)[0][0]
    except Exception as e:
        print(f"Stats/videos error: {e}")
    try:
        completed_reels = DatabaseManager.execute_query("SELECT COUNT(*) FROM projects WHERE status = 'completed'", fetch=True)[0][0]
    except Exception as e:
        print(f"Stats/projects error: {e}")
    try:
        result = DatabaseManager.execute_query("SELECT AVG(score) FROM segments", fetch=True)[0][0]
        avg_score = result or 0
    except Exception as e:
        print(f"Stats/segments error: {e}")
    
    avg_score_display = f"{int(avg_score * 100)}%" if avg_score < 1 else f"{int(avg_score)}%"
    
    return {
        "totalVideos": total_videos,
        "inProgress": 0,
        "completed": completed_reels,
        "avgScore": avg_score_display
    }

@app.get("/projects")
async def get_projects():
    """List all projects and master reels."""
    try:
        projects = DatabaseManager.execute_query(
            "SELECT id, name, status, created_at FROM projects ORDER BY created_at DESC",
            fetch=True
        )
        return [
            {"id": p[0], "name": p[1], "status": p[2], "date": p[3].strftime("%Y-%m-%d %H:%M") if p[3] else "Recent"}
            for p in projects
        ]
    except Exception as e:
        print(f"Projects Error: {e}")
        # Fallback if projects table doesn't exist yet
        return []

import asyncio
from fastapi import Response

@app.get("/status/{job_id}")
async def get_status(job_id: str, response: Response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    try:
        # 1. Validate UUID format
        import uuid as _uuid
        try:
            _uuid.UUID(job_id)
        except ValueError:
            return {"status": "not_found", "message": "Invalid job ID format"}

        # 2. DB Lookup
        rows = DatabaseManager.execute_query(
            "SELECT output_file, status FROM projects WHERE id = %s LIMIT 1",
            (job_id,), fetch=True
        )
        if not rows:
            return {"status": "processing", "message": "Initializing..."}

        output_filename, project_status = rows[0]

        # 3. State-based response
        if project_status == "failed":
            return {"status": "error", "message": "Pipeline execution failed"}

        if project_status == "completed":
            if output_filename:
                final_video = OUTPUT_DIR / output_filename
                if final_video.exists():
                    return {
                        "status": "completed",
                        "finalVideoUrl": f"http://localhost:8001/output/{output_filename}"
                    }
            return {"status": "processing", "message": "Preparing output file..."}

        return {
            "status": project_status or "processing",
            "message": f"Stage: {project_status}" if project_status else "Bootstrapping..."
        }

    except Exception as e:
        print(f"[STATUS ERROR] {job_id}: {e}")
        return {"status": "processing", "message": "Synchronizing..."}

@app.get("/analytics/{project_id}")
async def get_analytics(project_id: str):
    """Fetch deep AI insights for a specific project."""
    try:
        # 1. Fetch Videos
        videos = DatabaseManager.execute_query(
            "SELECT id, filename, duration, resolution, fps FROM videos WHERE project_id = %s",
            (project_id,), fetch=True
        )
        
        results = []
        for v in videos:
            v_id, fname, dur, res, fps = v
            # 2. Fetch Analysis
            analysis = DatabaseManager.execute_query(
                "SELECT blur_score, motion_score, face_detected, summary FROM analysis WHERE video_id = %s",
                (v_id,), fetch=True
            )
            # 3. Fetch Segments
            segments = DatabaseManager.execute_query(
                "SELECT start_time, end_time, reason, score FROM segments WHERE video_id = %s ORDER BY score DESC",
                (v_id,), fetch=True
            )
            
            results.append({
                "filename": fname,
                "metadata": {"duration": dur, "resolution": res, "fps": fps},
                "analysis": analysis[0] if analysis else None,
                "segments": [{"start": s[0], "end": s[1], "reason": s[2], "score": s[3]} for s in segments]
            })
            
        return results
    except Exception as e:
        print(f"Analytics Error: {e}")
        return {"error": str(e)}, 500


def run_pipeline(project_id: str, output_filename: str):
    """Orchestrate the full AI pipeline in order."""
    # 1. Thread safety & duplicate prevention
    with lock:
        if project_id in active_jobs:
            print(f"[LOCK] Project {project_id} already running. Skipping duplicate call.")
            return
        active_jobs.add(project_id)

    try:
        # Start state machine at analyzing
        DatabaseManager.update_project_status(project_id, 'analyzing')
        
        # Execute pipeline script
        cmd = ["python", "main.py", "--output", output_filename, "--project_id", project_id]
        subprocess.run(cmd, check=True)
        
        # Complete
        DatabaseManager.update_project_status(project_id, 'completed', output_filename)
        
    except Exception as e:
        print(f"Pipeline Error for project {project_id}: {e}")
        DatabaseManager.update_project_status(project_id, 'failed')
    finally:
        with lock:
            active_jobs.discard(project_id)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8001, reload=True)
