import os
import logging
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parent
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR = BASE_DIR / "temp"

def setup_directories():
    """Create necessary project directories if they don't exist."""
    for directory in [INPUT_DIR, OUTPUT_DIR, TEMP_DIR]:
        directory.mkdir(parents=True, exist_ok=True)
        print(f"[INFO] Directory checked/created: {directory}")

def setup_logging():
    """Setup basic logging configuration."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(BASE_DIR / "video_editor.log"),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger("AI-Video-Editor")

def clean_temp():
    """Clean the temp directory."""
    for file in TEMP_DIR.glob("*"):
        try:
            if file.is_file():
                file.unlink()
        except Exception as e:
            print(f"[ERROR] Failed to delete {file}: {e}")

if __name__ == "__main__":
    setup_directories()
    logger = setup_logging()
    logger.info("Utilities initialized.")
