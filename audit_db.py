import os
import psycopg2
import csv
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

def audit_and_export():
    try:
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        cur = conn.cursor()
        
        tables = ['videos', 'analysis', 'segments']
        
        for table in tables:
            # Count rows
            cur.execute(f"SELECT COUNT(*) FROM {table};")
            count = cur.fetchone()[0]
            print(f"Table '{table}' has {count} rows.")
            
            # Export to CSV
            cur.execute(f"SELECT * FROM {table};")
            rows = cur.fetchall()
            colnames = [desc[0] for desc in cur.description]
            
            csv_path = f"{table}_export.csv"
            with open(csv_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(colnames)
                writer.writerows(rows)
            print(f"Exported {table} to {csv_path}")
            
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    audit_and_export()
