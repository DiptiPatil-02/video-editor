import os
import psycopg2
from psycopg2 import pool
from dotenv import load_dotenv
import logging

load_dotenv()

# Database configuration from environment variables
DATABASE_URL = os.getenv("DATABASE_URL") # Priority connection string
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

# Professional Logger
logger = logging.getLogger("AI-Video-Editor.Database")

class DatabaseManager:
    _connection_pool = None

    @classmethod
    def _initialize_pool(cls):
        """Internal: Initialize the connection pool with SSL enforcement for Supabase."""
        if not cls._connection_pool:
            try:
                # Priority 1: Connection String (DSN)
                if DATABASE_URL:
                    cls._connection_pool = psycopg2.pool.SimpleConnectionPool(
                        1, 10, dsn=DATABASE_URL, sslmode='require'
                    )
                    logger.info("Universal Database Pool initialized via Connection String.")
                else:
                    # Priority 2: Individual Parameters
                    cls._connection_pool = psycopg2.pool.SimpleConnectionPool(
                        1, 10,
                        user=DB_USER,
                        password=DB_PASSWORD,
                        host=DB_HOST,
                        port=DB_PORT,
                        database=DB_NAME,
                        sslmode='require'
                    )
                    logger.info("Universal Database Pool initialized via Host Parameters.")
            except Exception as e:
                logger.error(f"FATAL: Database connectivity failed: {e}")
                raise

    @classmethod
    def get_connection(cls):
        """Safely fetch a connection from the singleton pool."""
        if not cls._connection_pool:
            cls._initialize_pool()
        return cls._connection_pool.getconn()

    @classmethod
    def release_connection(cls, conn):
        """Return connection to pool."""
        if cls._connection_pool:
            cls._connection_pool.putconn(conn)

    @classmethod
    def execute_query(cls, query, params=None, fetch=False):
        """
        Professional query executor with transaction safety and automatic commit.
        """
        conn = cls.get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                result = None
                if fetch:
                    result = cursor.fetchall()
                conn.commit()
                return result
        except Exception as e:
            conn.rollback()
            logger.error(f"Transaction failed: {e}")
            raise
        finally:
            cls.release_connection(conn)

    @classmethod
    def init_db(cls):
        """Create the production-grade schema with UUID support."""
        logger.info("Initializing Pro Supabase Schema...")
        
        # Extensions
        cls.execute_query("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\";")

        queries = [
            # 1. Videos Table
            """
            CREATE TABLE IF NOT EXISTS videos (
                id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                user_id UUID,                     -- Future: Auth integration
                project_id UUID,                  -- Future: Project organization
                filename TEXT UNIQUE NOT NULL,    -- physical disk name (salted)
                original_filename TEXT,           -- user-facing original name
                path TEXT NOT NULL,
                original_video_url TEXT,
                thumbnail_url TEXT,
                duration FLOAT,
                size_mb FLOAT,
                resolution TEXT,
                fps FLOAT,
                status TEXT DEFAULT 'completed',  -- uploaded / processing / completed / failed
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """,
            # 2. Analysis Table
            """
            CREATE TABLE IF NOT EXISTS analysis (
                id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                video_id UUID REFERENCES videos(id) ON DELETE CASCADE,
                blur_score FLOAT,
                motion_score FLOAT,
                brightness FLOAT,
                noise FLOAT,
                repetition_detected BOOLEAN DEFAULT FALSE,
                scene_changes INTEGER DEFAULT 0,
                face_detected BOOLEAN DEFAULT FALSE,
                audio_quality_score FLOAT,
                silence_percentage FLOAT,
                summary TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """,
            # 3. Segments Table
            """
            CREATE TABLE IF NOT EXISTS segments (
                id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                video_id UUID REFERENCES videos(id) ON DELETE CASCADE,
                start_time FLOAT,
                end_time FLOAT,
                action TEXT DEFAULT 'highlight',
                reason TEXT,
                score FLOAT,
                is_repeated BOOLEAN DEFAULT FALSE,
                is_blurry BOOLEAN DEFAULT FALSE,
                order_index INTEGER,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """,
            # 4. Projects Table (Master Reels)
            """
            CREATE TABLE IF NOT EXISTS projects (
                id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                name TEXT NOT NULL,
                status TEXT DEFAULT 'processing',
                output_file TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        ]
        
        for query in queries:
            cls.execute_query(query)

        # NOTE: Schema is now stable. Use CREATE TABLE IF NOT EXISTS.
        # cls.execute_query("DROP TABLE IF EXISTS segments CASCADE;")
        # cls.execute_query("DROP TABLE IF EXISTS analysis CASCADE;")
        # cls.execute_query("DROP TABLE IF EXISTS videos CASCADE;")

        try:
            cls.execute_query("ALTER TABLE videos ADD COLUMN IF NOT EXISTS original_filename TEXT;")
            logger.info("Database Migration: Added original_filename column to videos table.")
        except Exception: pass

        try:
            cls.execute_query("ALTER TABLE projects ADD COLUMN IF NOT EXISTS output_file TEXT;")
            logger.info("Database Migration: Added output_file column to projects table.")
        except Exception: pass

        try:
            cls.execute_query("ALTER TABLE analysis ADD COLUMN IF NOT EXISTS brightness FLOAT;")
            cls.execute_query("ALTER TABLE analysis ADD COLUMN IF NOT EXISTS noise FLOAT;")
            logger.info("Database Migration: Added brightness/noise columns to analysis table.")
        except Exception: pass

        try:
            # Use anonymous block to check for constraint existence before adding
            cls.execute_query("""
            DO $$ 
            BEGIN 
                IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'unique_video_analysis') THEN
                    ALTER TABLE analysis ADD CONSTRAINT unique_video_analysis UNIQUE (video_id);
                END IF;
            END $$;
            """)
            logger.info("Database Migration: Verified UNIQUE constraint on analysis(video_id).")
        except Exception as e:
            logger.warning(f"Constraint migration skipped/failed: {e}")

        logger.info("Pro Supabase Schema initialized successfully.")

    @classmethod
    def save_video(cls, data):
        """Save video metadata and return UUID."""
        query = """
        INSERT INTO videos (
            filename, original_filename, path, duration, size_mb, resolution, fps, status, 
            original_video_url, thumbnail_url, user_id, project_id
        ) 
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) 
        ON CONFLICT (filename) DO UPDATE SET 
            updated_at = CURRENT_TIMESTAMP,
            path = EXCLUDED.path,
            duration = EXCLUDED.duration,
            status = EXCLUDED.status,
            original_filename = EXCLUDED.original_filename
        RETURNING id;
        """
        vals = (
            data.get("filename"), data.get("original_filename"), str(data.get("path")), 
            data.get("duration"), data.get("size_mb"), data.get("resolution"), data.get("fps"),
            data.get("status", "completed"), data.get("original_video_url"), 
            data.get("thumbnail_url"), data.get("user_id"), data.get("project_id")
        )
        result = cls.execute_query(query, vals, fetch=True)
        return result[0][0] if result else None

    @classmethod
    def find_existing_video(cls, filename, size_mb, duration, strict=False):
        """
        Reuse check: See if we have already analyzed a file with the same 
        name OR same size and duration.
        """
        if strict:
            query = "SELECT id FROM videos WHERE original_filename = %s AND ABS(size_mb - %s) < 0.1 AND ABS(duration - %s) < 0.5 LIMIT 1;"
            params = (filename, size_mb, duration)
        else:
            # Loose match: same size and duration is usually enough to identify same content
            query = """
            SELECT id FROM videos 
            WHERE (original_filename = %s OR (ABS(size_mb - %s) < 0.05 AND ABS(duration - %s) < 0.2))
            LIMIT 1;
            """
            params = (filename, size_mb, duration)
            
        res = cls.execute_query(query, params, fetch=True)
        return res[0][0] if res else None

    @classmethod
    def save_analysis(cls, video_id, data):
        """Persist deep analysis results — Upsert logic."""
        query = """
        INSERT INTO analysis (
            video_id, blur_score, motion_score, brightness, noise,
            repetition_detected, scene_changes, face_detected, 
            audio_quality_score, silence_percentage, summary
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (video_id) DO UPDATE SET
            blur_score = EXCLUDED.blur_score,
            motion_score = EXCLUDED.motion_score,
            brightness = EXCLUDED.brightness,
            noise = EXCLUDED.noise,
            scene_changes = EXCLUDED.scene_changes,
            face_detected = EXCLUDED.face_detected,
            summary = EXCLUDED.summary,
            created_at = CURRENT_TIMESTAMP;
        """
        cls.execute_query(query, (
            video_id,
            data.get("avg_blur"),
            data.get("avg_motion"),
            data.get("avg_brightness"),
            data.get("avg_noise"),
            data.get("repetition_detected", False),
            data.get("scene_changes", 0),
            data.get("face_detected", False),
            data.get("audio_quality_score", 0.0),
            data.get("silence_percentage", 0.0),
            data.get("summary", "")
        ))

    @classmethod
    def save_segments(cls, video_id, segments_list):
        """Store high-interest segments after purging old ones for this video."""
        # 1. Purge
        cls.execute_query("DELETE FROM segments WHERE video_id = %s;", (video_id,))
        
        # 2. Batch Insert (Simulated for safety)
        for idx, data in enumerate(segments_list):
            query = """
            INSERT INTO segments (
                video_id, start_time, end_time, action, reason, score, 
                is_repeated, is_blurry, order_index
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
            """
            cls.execute_query(query, (
                video_id,
                data.get("start"),
                data.get("end"),
                data.get("action", "highlight"),
                data.get("reason"),
                data.get("score"),
                data.get("is_repeated", False),
                data.get("is_blurry", False),
                idx
            ))

    @classmethod
    def update_project_status(cls, project_id, new_status, output_file=None):
        """
        Enforce strict sequential pipeline execution using rank-based validation.
        Order: analyzing(1) -> selecting(2) -> timeline(3) -> rendering(4) -> completed(5)
        """
        STATUS_RANKS = {
            'failed': -1,
            'processing': 0,
            'analyzing': 1,
            'selecting': 2,
            'timeline': 3,
            'rendering': 4,
            'completed': 5
        }

        if not project_id:
            return

        try:
            # 1. Fetch current status
            res = cls.execute_query("SELECT status FROM projects WHERE id = %s", (project_id,), fetch=True)
            if not res:
                logger.warning(f"[STATUS] Project {project_id} not found.")
                return
            
            old_status = res[0][0]
            old_rank = STATUS_RANKS.get(old_status, 0)
            new_rank = STATUS_RANKS.get(new_status, 0)

            # 2. Validate transition
            # Rule: Only allow rank increase, OR allow transition to 'failed' at any time.
            if new_status != 'failed' and new_rank <= old_rank and old_status != 'failed' and new_status != old_status:
                logger.info(f"[STATUS] BLOCKED: {project_id} | {old_status} -> {new_status} (Out of order)")
                return

            # 3. Perform update
            if output_file:
                cls.execute_query(
                    "UPDATE projects SET status = %s, output_file = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                    (new_status, output_file, project_id)
                )
            else:
                cls.execute_query(
                    "UPDATE projects SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                    (new_status, project_id)
                )
            logger.info(f"[STATUS] SUCCESS: {project_id} | {old_status} ({old_rank}) -> {new_status} ({new_rank})")
            
        except Exception as e:
            logger.error(f"[STATUS] Failed to update status for {project_id}: {e}")

    @classmethod
    def save_result(cls, data):
        """Save the final master reel metadata."""
        query = """
        INSERT INTO videos (
            filename, path, duration, size_mb, resolution, fps, status,
            original_filename
        ) 
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s) 
        ON CONFLICT (filename) DO UPDATE SET 
            updated_at = CURRENT_TIMESTAMP,
            path = EXCLUDED.path,
            status = EXCLUDED.status
        RETURNING id;
        """
        vals = (
            data.get("filename"), str(data.get("path")), data.get("duration"), 
            data.get("size_mb"), data.get("resolution"), data.get("fps"),
            "completed", data.get("summary", "Master Reel Generated")
        )
        result = cls.execute_query(query, vals, fetch=True)
        return result[0][0] if result else None

if __name__ == "__main__":
    # Self-test initialization
    logging.basicConfig(level=logging.INFO)
    try:
        DatabaseManager.init_db()
        print("\n[PRO] Supabase connection and schema initialization: SUCCESS")
    except Exception as e:
        print(f"\n[FATAL] Integration Failed: {e}")
