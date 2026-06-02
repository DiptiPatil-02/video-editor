import sys
import cv2
from pathlib import Path
from utils import setup_directories, setup_logging, clean_temp, INPUT_DIR, OUTPUT_DIR, TEMP_DIR
from analyzer import VideoAnalyzer
from segmenter import VideoSegmenter
from scorer import SegmentScorer
from renderer import VideoRenderer
from database import DatabaseManager

# ─────────────────────────────────────────────────
# PIPELINE CONFIGURATION  (tune these as needed)
# ─────────────────────────────────────────────────
MIN_BLUR_THRESHOLD   = 12.0   # Loosened from 20.0 to be more inclusive
MIN_BRIGHTNESS       = 20.0   # Loosened from 30.0
MAX_NOISE_THRESHOLD  = 70.0   # Loosened from 55.0

MAX_CLIPS_PER_VIDEO  = 3      # Increased from 1 to allow more highlights per source
TOP_N_HIGHLIGHTS     = 12     # Increased from 8
MIN_SCORE_THRESHOLD  = 0.01   # More inclusive scoring

import argparse

def main():
    parser = argparse.ArgumentParser(description="AI Video Editor Pipeline")
    parser.add_argument("--input", type=str, help="Path to a specific input video file")
    parser.add_argument("--output", type=str, default=None, help="Output filename")
    parser.add_argument("--project_id", type=str, help="Project ID to link database records")
    parser.add_argument("--display_name", type=str, help="Original human-readable filename")
    args = parser.parse_args()

    setup_directories()
    logger = setup_logging()
    
    # Initialize Database (Supabase)
    try:
        DatabaseManager.init_db()
    except Exception as e:
        logger.error(f"Failed to connect to Supabase: {e}")
    
    logger.info("=" * 60)
    logger.info("  AI VIDEO EDITOR  —  Professional Pipeline v3.0")
    logger.info("=" * 60)

    # ── 1. Determine input videos ──────────────────────────────────
    raw_videos = []
    
    if args.input:
        input_path = Path(args.input)
        if not input_path.exists():
            logger.error(f"Input file not found: {args.input}")
            return
        raw_videos = [input_path]
    elif args.project_id:
        try:
            db_videos = DatabaseManager.execute_query(
                "SELECT filename FROM videos WHERE project_id = %s",
                (args.project_id,), fetch=True
            )
            for (fname,) in db_videos:
                p = INPUT_DIR / fname
                if p.exists():
                    raw_videos.append(p)
            
            if not raw_videos:
                logger.warning(f"No database-linked videos found for project: {args.project_id}. Falling back to folder scan.")
                video_exts = {".mp4", ".mov", ".avi", ".mkv", ".MP4", ".MOV"}
                raw_videos = sorted([f for f in INPUT_DIR.glob("*") if f.suffix in video_exts], key=lambda p: p.stat().st_size, reverse=True)
        except Exception as e:
            logger.error(f"DB Fetch Error: {e}")
    else:
        video_exts = {".mp4", ".mov", ".avi", ".mkv", ".MP4", ".MOV"}
        raw_videos = sorted([f for f in INPUT_DIR.glob("*") if f.suffix in video_exts], key=lambda p: p.stat().st_size, reverse=True)

    # ── 1.1 Content Deduplication ──────────────────────────────────
    input_videos = []
    seen_content = set() # (size_rounded, duration_rounded)
    
    logger.info(f"Deduplicating {len(raw_videos)} potential sources...")
    for p in raw_videos:
        try:
            import os
            size_mb = os.path.getsize(p) / (1024 * 1024)
            
            # Quick probe for duration
            cap = cv2.VideoCapture(str(p))
            dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / cap.get(cv2.CAP_PROP_FPS) if cap.get(cv2.CAP_PROP_FPS) > 0 else 0
            cap.release()
            
            # Identity key: round to avoid floating point precision issues
            content_key = (round(size_mb, 2), round(dur, 2))
            
            if content_key in seen_content:
                logger.info(f"  [skip] Duplicate content detected: {p.name}")
                continue
            
            seen_content.add(content_key)
            input_videos.append(p)
        except Exception as e:
            logger.warning(f"  [warn] Could not probe {p.name}: {e}")
            input_videos.append(p) # Fallback to including it

    logger.info(f"Processing {len(input_videos)} unique source videos.\n")

    # ── 4. Final selection ───────────────────────────────────────
    if args.project_id:
        DatabaseManager.update_project_status(args.project_id, 'selecting')

    # ── 2. Initialise tools ──────────────────────────────────────
    segmenter = VideoSegmenter()   # uses new professional defaults
    scorer    = SegmentScorer()
    renderer  = VideoRenderer(TEMP_DIR, OUTPUT_DIR)

    all_highlights = []

    # ── 3. Analysis & scoring loop ───────────────────────────────
    if args.project_id:
        DatabaseManager.update_project_status(args.project_id, 'analyzing')

    for i, video_path in enumerate(input_videos):
        logger.info(f"[{i+1}/{len(input_videos)}] Analysing: {video_path.name}")

        try:
            # ── Check for Existing Analysis (Optimization) ────────────────
            analysis = None
            
            # 1. Physical Filename Match (Fastest)
            existing_video = DatabaseManager.execute_query(
                "SELECT id, duration, fps, resolution FROM videos WHERE filename = %s", 
                (video_path.name,), fetch=True
            )
            
            # 2. Metadata Match (If filenames are unique/salted but content is same)
            if not existing_video:
                # We need a quick duration/size probes
                import os
                temp_cap = cv2.VideoCapture(str(video_path))
                v_dur = temp_cap.get(cv2.CAP_PROP_FRAME_COUNT) / temp_cap.get(cv2.CAP_PROP_FPS) if temp_cap.get(cv2.CAP_PROP_FPS) > 0 else 0
                temp_cap.release()
                v_size = os.path.getsize(video_path) / (1024 * 1024)
                
                v_id = DatabaseManager.find_existing_video(args.display_name or video_path.name, v_size, v_dur)
                if v_id:
                    existing_video = DatabaseManager.execute_query(
                        "SELECT id, duration, fps, resolution FROM videos WHERE id = %s", 
                        (v_id,), fetch=True
                    )

            if existing_video:
                v_id, v_dur, v_fps, v_res = existing_video[0]
                existing_analysis = DatabaseManager.execute_query(
                    "SELECT blur_score, motion_score, face_detected, scene_changes, brightness, noise FROM analysis WHERE video_id = %s",
                    (v_id,), fetch=True
                )
                if existing_analysis:
                    logger.info(f"  [cached-meta + fresh-metrics] Re-running frame scan for: {video_path.name}")
                    res = existing_analysis[0]
                    # Re-analyze to get per-frame metrics (needed by segmenter/scorer)
                    # We keep cached summary stats but MUST have live metrics list.
                    fresh_analyzer = VideoAnalyzer(video_path)
                    fresh_result = fresh_analyzer.analyze()
                    if fresh_result:
                        # Merge: prefer DB summary stats, use fresh per-frame metrics
                        analysis = fresh_result
                        analysis["avg_blur"] = res[0]
                        analysis["avg_motion"] = res[1]
                        analysis["face_detected"] = res[2]
                        analysis["scene_changes"] = res[3]
                        analysis["avg_brightness"] = res[4]
                    else:
                        logger.warning(f"  [warn] Fresh analyze failed for cached video: {video_path.name}")

            if not analysis:
                analyzer = VideoAnalyzer(video_path)
                analysis = analyzer.analyze()

            if not analysis:
                logger.warning(f"  ✗ Could not read: {video_path.name}")
                continue

            blur      = analysis.get("avg_blur", 0)
            brightness= analysis.get("avg_brightness", 0)
            duration  = analysis.get("duration", 0)

            logger.info(
                f"  Stats → blur={blur:.1f}  brightness={brightness:.1f}  "
                f"duration={duration:.1f}s"
            )

            # ── Quality gates ──────────────────────────────────
            if blur < MIN_BLUR_THRESHOLD:
                logger.warning(f"  ✗ REJECTED (blurry): {video_path.name}  blur={blur:.1f}")
                continue
            if brightness < MIN_BRIGHTNESS:
                logger.warning(f"  ✗ REJECTED (dark): {video_path.name}  brightness={brightness:.1f}")
                continue

            # ── Segment detection ──────────────────────────────
            segments = segmenter.detect_segments(analysis)
            if not segments:
                logger.warning(f"  ✗ No active segments in: {video_path.name}")
                continue

            # ── Scoring ────────────────────────────────────────
            scored = scorer.score_segments(segments, analysis)
            scored = [s for s in scored if s["score"] >= MIN_SCORE_THRESHOLD]

            if not scored:
                logger.warning(f"  ✗ All segments below score threshold: {video_path.name}")
                continue

            best = scored[:MAX_CLIPS_PER_VIDEO]
            for s in best:
                s["video_path"] = video_path
                s["video_id"]   = i

            all_highlights.extend(best)
            logger.info(
                f"  ✓ ACCEPTED — top segment score={best[0]['score']:.3f}  "
                f"({best[0]['start']:.1f}s→{best[0]['end']:.1f}s)"
            )

            # ── Supabase Persistence ──────────────────────────
            try:
                analysis["project_id"] = args.project_id
                analysis["original_filename"] = args.display_name or video_path.name
                db_video_id = DatabaseManager.save_video(analysis)
                DatabaseManager.save_analysis(db_video_id, analysis)
                DatabaseManager.save_segments(db_video_id, best)
                logger.info(f"  [ok] SYNCED to Supabase: {video_path.name}")
            except Exception as e:
                logger.warning(f"  [err] DATABASE SYNC FAILED: {e}")

        except Exception as e:
            logger.error(f"  [err] ERROR processing {video_path.name}: {e}", exc_info=True)

    # ── 4. Global Selection & Variety Filter ──────────────────
    if not all_highlights:
        logger.error("No highlights found. Check input quality or loosen thresholds.")
        return

    # Sort best-first globally
    all_highlights.sort(key=lambda x: x["score"], reverse=True)
    
    # Variety Filter: ensure diversity in the final reel
    final_edit = []
    video_counts = {}
    max_per_video = max(1, int(TOP_N_HIGHLIGHTS * 0.4)) # max 40% per source

    for h in all_highlights:
        vname = h["video_path"].name
        count = video_counts.get(vname, 0)
        if count < max_per_video:
            final_edit.append(h)
            video_counts[vname] = count + 1
        
        if len(final_edit) >= TOP_N_HIGHLIGHTS:
            break

    # Story sequence: build energy — sort lowest→highest score
    final_edit.sort(key=lambda x: x["score"])

    logger.info(f"\nEdit Plan (Enforced Variety): {len(final_edit)} clips selected.")
    for idx, s in enumerate(final_edit):
        logger.info(
            f"  Clip {idx+1}: {s['video_path'].name}  "
            f"{s['start']:.1f}s→{s['end']:.1f}s  "
            f"score={s['score']:.3f} — Reason: {s.get('reason', 'N/A')}"
        )

    # ── 5. Timeline Generation ──────────────────────────────────
    if not args.output:
        logger.info("=" * 60)
        logger.info("  ANALYSIS COMPLETE (No output file requested).")
        logger.info("=" * 60)
        return

    if args.project_id:
        DatabaseManager.update_project_status(args.project_id, 'timeline')

    # ── 6. Rendering ─────────────────────────────────────────────
    if args.project_id:
        DatabaseManager.update_project_status(args.project_id, 'rendering')

    logger.info("🎬 Rendering highlight reel...")
    clean_temp()
    rendered_clips = []

    for i, seg in enumerate(final_edit):
        clips = renderer.trim_segments(seg["video_path"], [seg], f"{seg['video_id']}_{i}")
        rendered_clips.extend(clips)

    if not args.output:
        logger.error("No output filename provided. Use --output <filename.mp4>")
        return

    final_video = renderer.concatenate_clips(rendered_clips, args.output)

    logger.info("=" * 60)
    if final_video:
        logger.info(f"  COMPLETE -> {final_video}")
        # ── Sync Master Reel to Supabase ───────────────────────
        try:
            import os
            file_stats = os.stat(final_video)
            master_data = {
                "filename": final_video.name,
                "path": str(final_video.absolute()),
                "duration": sum(s["duration"] for s in final_edit),
                "size_mb": file_stats.st_size / (1024 * 1024),
                "resolution": "1920x1080",
                "fps": 30,
                "summary": f"Highlight Reel: {len(final_edit)} clips from {len(input_videos)} sources."
            }
            DatabaseManager.save_result(master_data)
            logger.info(f"  SYNCED Master Reel to Supabase")
        except Exception as e:
            logger.warning(f"  DATABASE SYNC FAILED (Master Reel): {e}")
    else:
        logger.error("  Render failed. Check logs above.")
    logger.info("=" * 60)


if __name__ == "__main__":
    # Fix Windows terminal encoding for UTF-8
    try:
        import sys
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
    except Exception:
        pass
    main()
