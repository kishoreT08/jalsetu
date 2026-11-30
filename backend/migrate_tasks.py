import sqlite3

def run():
    con = sqlite3.connect('backend/jalsetu.db')
    cur = con.cursor()

    # Check tasks columns
    cols = [col[1] for col in cur.execute('PRAGMA table_info(tasks)').fetchall()]
    if 'after_work_evidence_id' not in cols:
        cur.execute('ALTER TABLE tasks ADD COLUMN after_work_evidence_id INTEGER REFERENCES evidence(id)')
        print('Added after_work_evidence_id to tasks')
    if 'rejection_reason' not in cols:
        cur.execute('ALTER TABLE tasks ADD COLUMN rejection_reason TEXT')
        print('Added rejection_reason to tasks')
    if 'review_notes' not in cols:
        cur.execute('ALTER TABLE tasks ADD COLUMN review_notes TEXT')
        print('Added review_notes to tasks')
    if 'reviewed_by_id' not in cols:
        cur.execute('ALTER TABLE tasks ADD COLUMN reviewed_by_id INTEGER REFERENCES users(id)')
        print('Added reviewed_by_id to tasks')
    if 'reviewed_at' not in cols:
        cur.execute('ALTER TABLE tasks ADD COLUMN reviewed_at DATETIME')
        print('Added reviewed_at to tasks')
    if 'submitted_at' not in cols:
        cur.execute('ALTER TABLE tasks ADD COLUMN submitted_at DATETIME')
        print('Added submitted_at to tasks')

    # Create task_notifications table if not existing
    cur.execute('''
    CREATE TABLE IF NOT EXISTS task_notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id INTEGER NOT NULL REFERENCES tasks(id),
        recipient_id INTEGER NOT NULL REFERENCES users(id),
        notification_type VARCHAR(50) NOT NULL,
        title VARCHAR(200) NOT NULL,
        message TEXT NOT NULL,
        is_read BOOLEAN DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    print('Verified task_notifications table')

    con.commit()
    con.close()
    print('Task schema migration complete')

if __name__ == '__main__':
    run()
