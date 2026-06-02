import logging
import numpy as np

logger = logging.getLogger("AI-Video-Editor.segmenter")

class VideoSegmenter:
    """
    Professional video segmenter.

    Strategy:
    1. Detect scene cuts via histogram correlation.
    2. Within each scene, find "active windows" — frames with faces or strong motion.
    3. Merge nearby active windows to avoid micro-clips.
    4. Trim junk from clip endpoints. Enforce min/max length.
    """

    def __init__(
        self,
        junk_start=1.5,      # Ignore first N seconds (camera shake, fade-in)
        junk_end=1.5,        # Ignore last N seconds
        min_segment_len=2.0, # Reject clips shorter than this
        max_segment_len=12.0,# Cap clips at this length to keep reel tight
        scene_threshold=0.70,# Lower = stricter scene cut detection (was 0.8)
        merge_gap=1.5,       # Merge active windows within this many seconds
    ):
        self.junk_start      = junk_start
        self.junk_end        = junk_end
        self.min_segment_len = min_segment_len
        self.max_segment_len = max_segment_len
        self.scene_threshold = scene_threshold
        self.merge_gap       = merge_gap

    def detect_segments(self, analysis_results):
        duration = analysis_results["duration"]
        metrics  = analysis_results["metrics"]

        base_start = self.junk_start
        base_end   = duration - self.junk_end

        if base_end <= base_start:
            logger.warning(f"Video too short ({duration:.1f}s).")
            return []

        # --- Step 1: Find scene boundaries ---
        scene_boundaries = [0]
        for i in range(1, len(metrics)):
            corr = metrics[i].get("scene_correlation", 1.0)
            if corr < self.scene_threshold:
                scene_boundaries.append(i)
        scene_boundaries.append(len(metrics))

        # --- Step 2: Within each scene, collect active frames ---
        active_timestamps = []
        for i in range(len(scene_boundaries) - 1):
            s_idx = scene_boundaries[i]
            e_idx = scene_boundaries[i + 1]
            scene_m = metrics[s_idx:e_idx]
            if not scene_m:
                continue

            # Dynamic threshold: motion must exceed 1.5x the scene median
            motions = [m["motion"] for m in scene_m]
            median_motion = float(np.median(motions)) if motions else 0.0
            motion_thresh = max(3.0, median_motion * 1.5)

            for m in scene_m:
                t = m["timestamp"]
                if t < base_start or t > base_end:
                    continue
                has_face   = m.get("faces", 0) > 0
                has_motion = m["motion"] > motion_thresh
                if has_face or has_motion:
                    active_timestamps.append(t)

        if not active_timestamps:
            # Fallback: take the most "interesting" 6-second window in the middle
            mid = (base_start + base_end) / 2
            half = 3.0
            seg = (max(base_start, mid - half), min(base_end, mid + half))
            if seg[1] - seg[0] >= self.min_segment_len:
                logger.info("No active frames found; using fallback center segment.")
                return [seg]
            return []

        # --- Step 3: Merge nearby active timestamps into segments ---
        active_timestamps.sort()
        raw_segments = []
        seg_start = active_timestamps[0]
        seg_end   = active_timestamps[0]

        for t in active_timestamps[1:]:
            if t - seg_end <= self.merge_gap:
                seg_end = t
            else:
                raw_segments.append((seg_start, seg_end))
                seg_start = t
                seg_end   = t
        raw_segments.append((seg_start, seg_end))

        # --- Step 4: Enforce min/max length and add padding ---
        PADDING = 0.5  # Add 0.5s of context on each side
        final_segments = []
        seen = set()

        for s, e in raw_segments:
            s = round(max(s - PADDING, base_start), 2)
            e = round(min(e + PADDING, base_end),   2)
            length = e - s

            if length < self.min_segment_len:
                continue

            # If segment is too long, take the middle max_segment_len seconds
            if length > self.max_segment_len:
                mid = (s + e) / 2
                s = round(mid - self.max_segment_len / 2, 2)
                e = round(mid + self.max_segment_len / 2, 2)

            key = (round(s, 1), round(e, 1))
            if key not in seen:
                final_segments.append((s, e))
                seen.add(key)

        logger.info(
            f"Detected {len(final_segments)} segments "
            f"(scene cuts: {len(scene_boundaries)-1}, active windows: {len(raw_segments)})."
        )
        return final_segments
