import logging
import numpy as np

logger = logging.getLogger("AI-Video-Editor.scorer")

class SegmentScorer:
    """
    Professional segment scorer using cinematic heuristics.
    
    Weights:
    - Subject Focus:  0.30 (Prefers close-ups/faces)
    - Action Peak:    0.25 (Action energy)
    - Sharpness:      0.20 (Blur avoidance)
    - Quality:        0.15 (Light/Noise)
    - Vibrancy:       0.10 (Color richness)
    """

    def __init__(self):
        self.w_subject  = 0.30
        self.w_action   = 0.25
        self.w_sharp    = 0.20
        self.w_quality  = 0.15
        self.w_vibrancy = 0.10

    def score_segments(self, segments, analysis_results):
        if not segments: return []
        metrics = analysis_results.get("metrics", [])
        if not metrics: return []

        scored_segments = []

        for start, end in segments:
            seg_metrics = [m for m in metrics if start <= m["timestamp"] <= end]
            if not seg_metrics: continue

            # Extract basic metrics
            blurs     = [m["blur"]       for m in seg_metrics]
            motions    = [m["motion"]     for m in seg_metrics]
            face_scales= [m.get("max_face_scale", 0) for m in seg_metrics]
            vibrancies= [m.get("vibrancy", 0)   for m in seg_metrics]
            brights    = [m["brightness"] for m in seg_metrics]
            noises     = [m["noise"]      for m in seg_metrics]
            bboxes     = [m.get("bbox")   for m in seg_metrics if m.get("bbox")]
            
            # Compute Average Bounding Box for Cinematic Zoom
            avg_bbox = None
            if bboxes:
                avg_bbox = [float(np.mean([b[i] for b in bboxes])) for i in range(4)]

            # 1. Subject Focus (Combination of consistency and peak)
            max_face = float(np.max(face_scales)) if face_scales else 0
            avg_face = float(np.mean(face_scales)) if face_scales else 0
            subject_score = (max_face * 0.7) + (avg_face * 0.3) 

            # 2. Action Peak (80th percentile motion)
            action_score = float(np.percentile(motions, 80))
            
            # 3. Sharpness
            sharpness_score = float(np.mean(blurs))
            
            # 4. Vibrancy
            avg_vibrancy = float(np.mean(vibrancies))

            # 5. Lighting Quality
            avg_bright = float(np.mean(brights))
            lighting_val = 1.0 - min(abs(avg_bright - 135) / 135.0, 1.0)
            avg_noise = float(np.mean(noises))
            noise_penalty = min(avg_noise / 60.0, 0.4)
            quality_score = max(0.0, lighting_val - noise_penalty)

            # Determine "Reason" for selection
            reason = "High Interest Moment"
            if subject_score > 0.15: reason = "Close-up Subject"
            elif action_score > 15:  reason = "Action Peak"
            elif avg_vibrancy > 130: reason = "Vibrant Visuals"

            scored_segments.append({
                "start": start,
                "end": end,
                "subject_val": subject_score,
                "action_val": action_score,
                "sharp_val": sharpness_score,
                "vibrancy_val": avg_vibrancy,
                "quality_val": quality_score,
                "duration": float(end - start),
                "reason": reason,
                "avg_bbox": avg_bbox
            })

        if not scored_segments: return []

        # Temporal Smoothing Pass for Cinematic Zoom
        # Rule: smoothed_bbox = (previous * 0.7 + current * 0.3)
        last_valid_bbox = None
        for seg in scored_segments:
            curr_bbox = seg.get("avg_bbox")
            if curr_bbox:
                if last_valid_bbox:
                    # Smooth: 70% stability from previous, 30% responsiveness to current
                    seg["avg_bbox"] = [
                        float(last_valid_bbox[i] * 0.7 + curr_bbox[i] * 0.3)
                        for i in range(4)
                    ]
                last_valid_bbox = seg["avg_bbox"]
            else:
                # No detection in this segment, keep last valid if available for context
                # (but usually renderer handles None as 'no zoom')
                pass

        # Normalization Pass
        all_sharp  = [s["sharp_val"] for s in scored_segments]
        all_action = [s["action_val"] for s in scored_segments]
        all_vib    = [s["vibrancy_val"] for s in scored_segments]
        
        max_sharp  = max(all_sharp) if max(all_sharp) > 0 else 1.0
        max_action = max(all_action) if max(all_action) > 0 else 1.0
        max_vib    = max(all_vib) if max(all_vib) > 0 else 1.0

        for s in scored_segments:
            n_sharp  = s["sharp_val"] / max_sharp
            n_action = s["action_val"] / max_action
            n_vib    = s["vibrancy_val"] / max_vib
            
            # Subject score weighting: boost medium-to-large faces
            n_subject = min(s["subject_val"] / 0.25, 1.0) # 25% of frame is ideal focal point

            score = (
                self.w_subject  * n_subject +
                self.w_action   * n_action +
                self.w_sharp    * n_sharp +
                self.w_vibrancy * n_vib +
                self.w_quality  * s["quality_val"]
            )
            
            # Duration Penalty (<2s is too jumpy)
            if s["duration"] < 2.0: score *= 0.7
            
            s["score"] = float(round(min(max(score, 0.0), 1.0), 4))

        scored_segments.sort(key=lambda x: x["score"], reverse=True)
        return scored_segments
