import sqlite3

def run():
    con = sqlite3.connect('backend/jalsetu.db')
    cur = con.cursor()

    cols = [col[1] for col in cur.execute('PRAGMA table_info(meetings)').fetchall()]
    if 'title' not in cols:
        cur.execute('ALTER TABLE meetings ADD COLUMN title VARCHAR(200)')
        print('Added title to meetings')

    cols_md = [col[1] for col in cur.execute('PRAGMA table_info(meeting_decisions)').fetchall()]
    if 'discussion_notes' not in cols_md:
        cur.execute('ALTER TABLE meeting_decisions ADD COLUMN discussion_notes TEXT')
        print('Added discussion_notes to meeting_decisions')
    if 'responsible_person' not in cols_md:
        cur.execute('ALTER TABLE meeting_decisions ADD COLUMN responsible_person VARCHAR(150)')
        print('Added responsible_person to meeting_decisions')
    if 'deadline' not in cols_md:
        cur.execute('ALTER TABLE meeting_decisions ADD COLUMN deadline DATE')
        print('Added deadline to meeting_decisions')
    if 'status' not in cols_md:
        cur.execute('ALTER TABLE meeting_decisions ADD COLUMN status VARCHAR(30) DEFAULT "not_discussed"')
        print('Added status to meeting_decisions')
    if 'carried_from_meeting_id' not in cols_md:
        cur.execute('ALTER TABLE meeting_decisions ADD COLUMN carried_from_meeting_id INTEGER REFERENCES meetings(id)')
        print('Added carried_from_meeting_id to meeting_decisions')

    con.commit()
    con.close()
    print('Schema upgrade complete')

if __name__ == '__main__':
    run()
