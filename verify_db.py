import sys
sys.path.insert(0, 'd:/Video-editor')
from database import DatabaseManager
import logging
logging.disable(logging.CRITICAL)
DatabaseManager.init_db()
count = DatabaseManager.execute_query('SELECT COUNT(*) FROM videos', fetch=True)[0][0]
print('TOTAL=%d' % count)
completed = DatabaseManager.execute_query("SELECT COUNT(*) FROM projects WHERE status = 'completed'", fetch=True)[0][0]
print('COMPLETED_HIGHLIGHTS=%d' % completed)
rows = DatabaseManager.execute_query(
    "SELECT id, filename, original_filename, created_at FROM videos WHERE original_filename = 'WhatsApp_Video_test.mp4' ORDER BY created_at DESC LIMIT 5",
    fetch=True)
print('SAMPLE ROWS:')
for r in rows:
    print('  id=%s | file=%s | orig=%s | created=%s' % (r[0], r[1], r[2], r[3]))
