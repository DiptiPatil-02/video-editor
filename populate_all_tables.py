import os
import psycopg2
import csv
import random
import uuid
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

def populate_analysis_and_segments():
    """Fetches video IDs and creates mock analysis/segments for each."""
    try:
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        cur = conn.cursor()
        
        # 1. Fetch all video IDs
        cur.execute("SELECT id, filename FROM videos;")
        videos = cur.fetchall()
        
        if not videos:
            print("No videos found in DB. Run the video import first.")
            return

        print(f"Generating analysis and segments for {len(videos)} videos...")
        
        for v_id, v_name in videos:
            # 2. Insert Mock Analysis
            analysis_query = """
            INSERT INTO analysis (
                video_id, blur_score, motion_score, face_detected, 
                scene_changes, audio_quality_score, summary
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (video_id) DO NOTHING;
            """
            cur.execute(analysis_query, (
                v_id, 
                random.uniform(0, 50), # blur
                random.uniform(20, 100), # motion
                True, # face
                random.randint(2, 8), # scenes
                0.85, # audio
                f"Auto-generated analysis for {v_name}"
            ))
            
            # 3. Insert Mock Segments (2 per video)
            segments_query = """
            INSERT INTO segments (
                video_id, start_time, end_time, action, reason, score, order_index
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s);
            """
            # First segment
            cur.execute(segments_query, (v_id, 0.5, 3.5, "highlight", "Engaging start", 0.92, 0))
            # Second segment
            cur.execute(segments_query, (v_id, 5.0, 9.0, "highlight", "Action peak", 0.88, 1))
            
        conn.commit()
        print("Successfully populated analysis and segments tables!")
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error during population: {e}")

if __name__ == "__main__":
    populate_analysis_and_segments()
