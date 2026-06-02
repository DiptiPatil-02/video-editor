# diagnostic.py
import os
import psycopg2
from database import DatabaseManager
from dotenv import load_dotenv

load_dotenv()

def run_diagnostic():
    print("--- AI Video Editor: Database Diagnostic ---")
    db_url = os.getenv("DATABASE_URL")
    print(f"DATABASE_URL: {db_url}")
    
    try:
        DatabaseManager._initialize_pool()
        v_count = DatabaseManager.execute_query("SELECT COUNT(*) FROM videos", fetch=True)[0][0]
        p_count = DatabaseManager.execute_query("SELECT COUNT(*) FROM projects", fetch=True)[0][0]
        s_count = DatabaseManager.execute_query("SELECT COUNT(*) FROM segments", fetch=True)[0][0]
        
        print(f"SUCCESS: Connected to database.")
        print(f"  - Videos: {v_count}")
        print(f"  - Projects: {p_count}")
        print(f"  - Segments: {s_count}")
        
    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == "__main__":
    run_diagnostic()
