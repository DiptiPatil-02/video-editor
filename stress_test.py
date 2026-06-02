"""
Concurrency Stress Test: Upload 13 videos simultaneously.
Windows-compatible version.
"""
import sys
import os
import requests
import threading
import time
import shutil
from pathlib import Path

API_URL = "http://localhost:8001/upload"
TEST_DIR = Path("d:/Video-editor/test_upload_files")
TEST_DIR.mkdir(exist_ok=True)

# Find a real MP4 to use as a source
REAL_VIDEO = None
for search_dir in ["d:/Video-editor/input", "d:/Video-editor/output"]:
    p = Path(search_dir)
    if p.is_dir():
        for f in p.glob("*.mp4"):
            REAL_VIDEO = f
            break
    if REAL_VIDEO:
        break

if not REAL_VIDEO:
    # Create a minimal dummy mp4-like file
    dummy = TEST_DIR / "dummy_test.mp4"
    with open(dummy, "wb") as f:
        f.write(bytes([0x00, 0x00, 0x00, 0x18, 0x66, 0x74, 0x79, 0x70]) + b'\x00' * 2048)
    REAL_VIDEO = dummy
    print(f"[WARN] No real MP4 found, using dummy file: {REAL_VIDEO}")

print(f"[INFO] Using video source: {REAL_VIDEO}")

# Create 13 copies with the SAME original name to simulate collision
FILES = []
for i in range(13):
    dest = TEST_DIR / f"copy_{i}.mp4"
    shutil.copy2(REAL_VIDEO, dest)
    FILES.append((dest, "WhatsApp_Video_test.mp4"))

print(f"[INFO] Created {len(FILES)} test files, all with original name: 'WhatsApp_Video_test.mp4'")

results = []
lock = threading.Lock()

def upload(index, filepath, original_name):
    try:
        with open(filepath, "rb") as f:
            response = requests.post(API_URL, files={"video": (original_name, f, "video/mp4")}, timeout=30)
        body = response.json()
        with lock:
            results.append({"index": index, "status": response.status_code, "filename": body.get("filename"), "original": body.get("originalName")})
            print(f"[{index}] OK stored_as={body.get('filename')} original={body.get('originalName')}")
    except Exception as e:
        with lock:
            results.append({"index": index, "error": str(e)})
            print(f"[{index}] ERROR: {e}")

# Launch all 13 simultaneously
threads = [threading.Thread(target=upload, args=(i+1, fp, name)) for i, (fp, name) in enumerate(FILES)]
start = time.time()
print(f"\n[START] Launching {len(threads)} simultaneous uploads...")
for t in threads:
    t.start()
for t in threads:
    t.join()

elapsed = time.time() - start
print(f"\n[DONE] All uploads completed in {elapsed:.1f}s")
successful = sum(1 for r in results if r.get("status") == 200)
failed = sum(1 for r in results if "error" in r)
print(f"[RESULT] Successful={successful}/13  Failed={failed}/13")

stored_names = [r.get("filename") for r in results if r.get("filename")]
unique_stored = len(set(stored_names))
print(f"[RESULT] Unique stored filenames returned by API: {unique_stored}/13")
