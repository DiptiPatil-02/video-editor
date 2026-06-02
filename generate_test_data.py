import cv2
import numpy as np
from pathlib import Path

def create_test_video(output_path, duration=5, fps=30, size=(640, 480)):
    """Create a dummy video with some motion and text."""
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(str(output_path), fourcc, fps, size)
    
    for i in range(duration * fps):
        frame = np.zeros((size[1], size[0], 3), dtype=np.uint8)
        # Add a moving circle
        center = (int(size[0]/2 + 100 * np.sin(i/10)), int(size[1]/2 + 100 * np.cos(i/10)))
        cv2.circle(frame, center, 50, (0, 255, 0), -1)
        
        # Add some text
        cv2.putText(frame, f"Frame {i}", (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        
        # Add some "noise" to prevent too low blur scores sometimes
        noise = np.random.randint(0, 50, (size[1], size[0], 3), dtype=np.uint8)
        frame = cv2.add(frame, noise)
        
        out.write(frame)
        
    out.release()
    print(f"Created test video: {output_path}")

if __name__ == "__main__":
    input_dir = Path("input")
    input_dir.mkdir(exist_ok=True)
    create_test_video(input_dir / "test_video_1.mp4", duration=10)
    create_test_video(input_dir / "test_video_2.mp4", duration=5)
