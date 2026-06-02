import sys
sys.path.insert(0, 'd:/Video-editor')
from database import DatabaseManager
import logging, uuid, threading
logging.disable(logging.CRITICAL)
DatabaseManager.init_db()

count_before = DatabaseManager.execute_query('SELECT COUNT(*) FROM videos', fetch=True)[0][0]
print('BEFORE=%d' % count_before)

results = []
lock = threading.Lock()

def insert_one(i):
    unique_filename = 'WhatsApp_Video_test_%s.mp4' % uuid.uuid4().hex[:8]
    data = {
        'filename': unique_filename,
        'original_filename': 'WhatsApp_Video_test.mp4',
        'path': 'd:/Video-editor/input/%s' % unique_filename,
        'duration': 10.5,
        'size_mb': 2.1,
        'resolution': '1920x1080',
        'fps': 30.0,
        'status': 'completed'
    }
    vid_id = DatabaseManager.save_video(data)
    with lock:
        results.append({'id': str(vid_id), 'filename': unique_filename})
        print('RESULT idx=%d id=%s file=%s' % (i, str(vid_id), unique_filename))

threads = [threading.Thread(target=insert_one, args=(i,)) for i in range(13)]
for t in threads: t.start()
for t in threads: t.join()

count_after = DatabaseManager.execute_query('SELECT COUNT(*) FROM videos', fetch=True)[0][0]
print('AFTER=%d' % count_after)
print('NEW_ROWS=%d' % (count_after - count_before))
print('UNIQUE_IDS=%d' % len(set(r['id'] for r in results)))
print('UNIQUE_FILES=%d' % len(set(r['filename'] for r in results)))

rows = DatabaseManager.execute_query(
    "SELECT id, filename, original_filename, created_at FROM videos WHERE filename LIKE 'WhatsApp_Video_test_%' ORDER BY created_at DESC LIMIT 5",
    fetch=True)
print('SAMPLE ROWS:')
for r in rows:
    print('  id=%s | file=%s | orig=%s | created=%s' % (r[0], r[1], r[2], r[3]))
