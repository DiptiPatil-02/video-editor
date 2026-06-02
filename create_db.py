import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

def create_database():
    try:
        # Connect to default 'postgres' database to create the new one
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        conn.autocommit = True
        cur = conn.cursor()
        
        print("Checking if 'aivideo' database exists...")
        cur.execute("SELECT 1 FROM pg_database WHERE datname = 'aivideo';")
        exists = cur.fetchone()
        
        if not exists:
            print("Creating database 'aivideo'...")
            cur.execute("CREATE DATABASE aivideo;")
            print("Database 'aivideo' created successfully!")
        else:
            print("Database 'aivideo' already exists.")
            
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error creating database: {e}")

if __name__ == "__main__":
    create_database()
