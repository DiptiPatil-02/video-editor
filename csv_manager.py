import os
import psycopg2
import csv
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
INPUT_DIR = Path("input")

def generate_csv():
    """Generates a CSV from files in the input folder with valid UUID targets."""
    video_exts = {".mp4", ".mov", ".avi", ".mkv"}
    files = [f for f in INPUT_DIR.glob("*") if f.suffix.lower() in video_exts]
    
    csv_path = "videos_to_import.csv"
    headers = ["filename", "path", "duration", "size_mb", "resolution", "fps", "status", "project_id"]
    
    # Use a null string for project_id or a valid UUID format
    # We will pass None to the importer if we want NULL
    
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        for f_path in files:
            writer.writerow([
                f_path.name,
                str(f_path.absolute()),
                0.0,
                round(f_path.stat().st_size / (1024 * 1024), 2),
                "1920x1080",
                30.0,
                "pending_analysis",
                "" # empty string for project_id (NULL)
            ])
            
    print(f"Generated '{csv_path}' with {len(files)} entries.")

def import_from_csv(csv_path):
    """Imports rows from a CSV into the 'videos' table."""
    try:
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        cur = conn.cursor()
        
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            count = 0
            for row in reader:
                # Convert empty string project_id to None
                proj_id = row['project_id'] if row['project_id'].strip() else None
                
                query = """
                INSERT INTO videos (filename, path, duration, size_mb, resolution, fps, status, project_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (filename) DO UPDATE SET updated_at = CURRENT_TIMESTAMP;
                """
                cur.execute(query, (
                    row['filename'], row['path'], float(row['duration']), 
                    float(row['size_mb']), row['resolution'], float(row['fps']), 
                    row['status'], proj_id
                ))
                count += 1
                
        conn.commit()
        print(f"Import successful! {count} rows pushed to Supabase.")
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error during import: {e}")

if __name__ == "__main__":
    generate_csv()
    import_from_csv("videos_to_import.csv")
