import os
import cv2
import numpy as np
import logging
from pathlib import Path

logger = logging.getLogger("AI-Video-Editor.analyzer")

class VideoAnalyzer:
    def __init__(self, video_path):
        self.video_path = str(video_path)
        self.cap = cv2.VideoCapture(self.video_path)
        if not self.cap.isOpened():
            logger.error(f"Could not open video file: {self.video_path}")
            raise ValueError(f"Could not open video file: {self.video_path}")
        
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.frame_count = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.duration = self.frame_count / self.fps if self.fps > 0 else 0
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        # Load face cascade (Class-level candidate for efficiency)
        self._load_cascade()
    
    def _load_cascade(self):
        if not hasattr(self, 'face_cascade') or self.face_cascade is None:
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            self.face_cascade = cv2.CascadeClassifier(cascade_path)
            if self.face_cascade.empty():
                logger.warning("Warning: Face cascade could not be loaded.")

    def analyze(self, sample_rate=5.0):
        """Perform quality check and metadata extraction."""
        if not self.cap.isOpened():
            return None

        try:
            # Metadata
            fps = self.fps
            width = self.width
            height = self.height
            duration = self.duration
            file_size_mb = os.path.getsize(self.video_path) / (1024 * 1024)

            logger.info(f"Performance Analysis: {self.video_path} @ {sample_rate} fps (640x360 scale)")
            
            frame_interval = max(1, int(self.fps / sample_rate))
            metrics = []
            
            prev_gray = None
            prev_hist = None
            
            # Increased resolution for better AI accuracy (640x360)
            target_width = 640
            target_height = int(target_width * (self.height / self.width))
            
            current_frame = 0
            while current_frame < self.frame_count:
                # Sequential Grab: skip frames efficiently
                for _ in range(frame_interval - 1):
                    self.cap.grab()
                    current_frame += 1
                
                ret, frame = self.cap.read()
                current_frame += 1
                if not ret or frame is None:
                    break
                
                # Resize once for efficiency
                small_frame = cv2.resize(frame, (target_width, target_height))
                gray = cv2.cvtColor(small_frame, cv2.COLOR_BGR2GRAY)
                
                # 1. Blur Detection
                blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()
                
                # 2. Motion Detection
                motion_score = 0
                if prev_gray is not None:
                    diff = cv2.absdiff(gray, prev_gray)
                    motion_score = np.mean(diff)
                
                # 3. Brightness & Noise
                mean_bright, std_noise = cv2.meanStdDev(gray)
                brightness = float(mean_bright[0][0])
                noise = float(std_noise[0][0])
                
                face_count = 0
                max_face_scale = 0
                if self.face_cascade is not None and not self.face_cascade.empty():
                    faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
                    face_count = len(faces)
                    if face_count > 0:
                        max_face_scale = max([(w * h) / (target_width * target_height) for (x, y, w, h) in faces])
                
                # 5. Cinematic Vibrancy (HSV Saturation)
                hsv = cv2.cvtColor(small_frame, cv2.COLOR_BGR2HSV)
                vibrancy = np.mean(hsv[:, :, 1])
                
                # 6. Scene Change Detection
                hist = cv2.calcHist([small_frame], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
                hist = cv2.normalize(hist, hist).flatten()
                
                scene_score = 0
                if prev_hist is not None:
                    scene_score = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL)
                
                metrics.append({
                    "timestamp": (current_frame - 1) / self.fps,
                    "blur": float(blur_score),
                    "motion": float(motion_score),
                    "brightness": brightness,
                    "noise": noise,
                    "faces": int(face_count),
                    "max_face_scale": float(max_face_scale),
                    "vibrancy": float(vibrancy),
                    "scene_correlation": float(scene_score) if prev_hist is not None else 1.0,
                    "bbox": [float(faces[0][0]/target_width), float(faces[0][1]/target_height), float(faces[0][2]/target_width), float(faces[0][3]/target_height)] if face_count > 0 else None
                })
                
                prev_gray = gray
                prev_hist = hist
                
            # Finalize metrics
            avg_blur = np.mean([m["blur"] for m in metrics]) if metrics else 0
            avg_brightness = np.mean([m["brightness"] for m in metrics]) if metrics else 0
            avg_motion = np.mean([m["motion"] for m in metrics]) if metrics else 0
            avg_vibrancy = np.mean([m["vibrancy"] for m in metrics]) if metrics else 0
            avg_noise = np.mean([m["noise"] for m in metrics]) if metrics else 0

            results = {
                "filename": Path(self.video_path).name,
                "path": self.video_path,
                "duration": duration,
                "fps": fps,
                "resolution": f"{width}x{height}",
                "size_mb": round(file_size_mb, 2),
                "avg_blur": float(avg_blur),
                "avg_brightness": float(avg_brightness),
                "avg_motion": float(avg_motion),
                "avg_vibrancy": float(avg_vibrancy),
                "avg_noise": float(avg_noise),
                "face_detected": any(m["faces"] > 0 for m in metrics),
                "scene_changes": sum(1 for m in metrics if m.get("scene_correlation", 1) < 0.7),
                "metrics": metrics
            }
            
            logger.info(f"Analysis Complete: {results['filename']} (Speed boost active)")
            return results
        finally:
            self.cap.release()

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        analyzer = VideoAnalyzer(sys.argv[1])
        results = analyzer.analyze()
        if results:
            print(f"Results: Blur={results['avg_blur']:.2f}, Motion={results['avg_motion']:.2f}")
