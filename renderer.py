import subprocess
import logging
from pathlib import Path

logger = logging.getLogger("AI-Video-Editor.renderer")


class VideoRenderer:
    """
    Professional video renderer using FFmpeg.

    Key features:
    - Hardware-aware fast encoding with CRF 20 (good quality/speed balance).
    - Audio loudness normalization (EBU R128) so all clips sound consistent.
    - Stable 1080p output with black-bar padding for mixed-resolution sources.
    - Robust concat with re-encode fallback.
    """

    def __init__(self, temp_dir, output_dir, target_res=(1920, 1080), target_fps=30):
        self.temp_dir  = Path(temp_dir)
        self.output_dir = Path(output_dir)
        self.target_w, self.target_h = target_res
        self.target_fps = target_fps

    # ------------------------------------------------------------------ #
    #  trim_segments                                                        #
    # ------------------------------------------------------------------ #
    def trim_segments(self, video_path, segments, video_id):
        """
        Trim + standardize each segment.
        Returns list of Paths to trimmed clips.
        """
        clip_paths = []

        for i, seg in enumerate(segments):
            s, e   = seg["start"], seg["end"]
            duration = round(e - s, 3)
            out_path = self.temp_dir / f"clip_{video_id}_{i}.mp4"

            logger.info(f"Trimming: {s:.2f}s → {e:.2f}s  ({duration:.2f}s)  → {out_path.name}")

            # Video filter:
            # 1. Cinematic Zoom (Social Highlight): If a subject was detected, crop in on them
            # 2. Scale to fit 1080p while keeping aspect ratio
            # 3. Pad to exact 1080p with centered black bars
            
            zoom_filter = ""
            if seg.get("avg_bbox"):
                # avg_bbox: [cx, cy, w, h] normalized
                cx, cy = seg["avg_bbox"][0] * self.target_w, seg["avg_bbox"][1] * self.target_h
                # We want a 1.25x zoom (crop to 80% of width/height)
                v_w, v_h = self.target_w * 0.8, self.target_h * 0.8
                x, y = max(0, cx - v_w/2), max(0, cy - v_h/2)
                # Ensure crop doesn't bleed out
                x = min(x, self.target_w - v_w)
                y = min(y, self.target_h - v_h)
                zoom_filter = f"crop={int(v_w)}:{int(v_h)}:{int(x)}:{int(y)},"

            vf = (
                f"{zoom_filter}"
                f"scale={self.target_w}:{self.target_h}"
                f":force_original_aspect_ratio=decrease,"
                f"pad={self.target_w}:{self.target_h}:(ow-iw)/2:(oh-ih)/2:color=black,"
                f"fps={self.target_fps},"
                f"format=yuv420p"
            )

            cmd = [
                "ffmpeg", "-y",
                # Seek BEFORE -i for speed (key-frame accurate enough for highlights)
                "-ss", str(s), "-t", str(duration),
                "-i", str(video_path),
                # Video
                "-vf", vf,
                "-c:v", "libx264",
                "-crf", "20",            # Quality: 18=huge, 23=default, 20=sweet spot
                "-preset", "veryfast",   # faster encoding, good quality
                "-profile:v", "high", "-level", "4.0",
                # Audio — loudnorm for consistent volume across clips
                "-af", "aresample=44100,loudnorm=I=-16:TP=-1.5:LRA=11",
                "-c:a", "aac", "-b:a", "192k", "-ac", "2",
                # Misc
                "-avoid_negative_ts", "make_zero",
                "-movflags", "+faststart",   # Better for streaming/playback
                str(out_path),
            ]

            try:
                subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=120)
                clip_paths.append(out_path)
                logger.info(f"Clip saved: {out_path.name}")
            except subprocess.TimeoutExpired:
                logger.error(f"FFmpeg timed out on {out_path.name}")
            except subprocess.CalledProcessError as err:
                logger.error(f"FFmpeg error on {out_path.name}:\n{err.stderr[-500:]}")

        return clip_paths

    # ------------------------------------------------------------------ #
    #  concatenate_clips                                                    #
    # ------------------------------------------------------------------ #
    def concatenate_clips(self, clip_paths, output_filename):
        """
        Concatenate standardized clips into a single final video.
        Uses stream-copy for speed (all clips are already identical format).
        Falls back to re-encode if copy fails.
        """
        if not clip_paths:
            logger.warning("No clips to concatenate.")
            return None

        # Deduplicate while preserving order
        seen  = set()
        unique_clips = []
        for p in clip_paths:
            key = str(p.absolute())
            if key not in seen:
                unique_clips.append(p)
                seen.add(key)

        if not unique_clips:
            logger.warning("All clips were duplicates — nothing to render.")
            return None

        output_path  = self.output_dir / output_filename
        concat_file  = self.temp_dir / "concat_list.txt"

        with open(concat_file, "w", encoding="utf-8") as f:
            for p in unique_clips:
                safe_path = str(p.absolute()).replace("\\", "/")
                f.write(f"file '{safe_path}'\n")

        logger.info(f"Concatenating {len(unique_clips)} clips → {output_path}")

        # Primary attempt: stream copy (fast, lossless quality)
        cmd_copy = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_file),
            "-c", "copy",
            "-movflags", "+faststart",
            str(output_path),
        ]

        try:
            subprocess.run(cmd_copy, capture_output=True, text=True, check=True, timeout=600)
            logger.info(f"✅ Final video saved: {output_path}")
            return output_path
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            stderr = getattr(e, "stderr", "")
            logger.warning(f"Stream-copy failed, re-encoding: {stderr[-300:]}")

        # Fallback: full re-encode (slower but always works)
        cmd_encode = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_file),
            "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            str(output_path),
        ]

        try:
            subprocess.run(cmd_encode, capture_output=True, text=True, check=True, timeout=1200)
            logger.info(f"✅ Final video saved (re-encoded): {output_path}")
            return output_path
        except Exception as ex:
            logger.error(f"❌ Fatal render failure: {ex}")
            return None