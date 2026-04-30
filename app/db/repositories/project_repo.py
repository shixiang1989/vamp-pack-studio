from datetime import datetime
from app.db.sqlite_manager import SQLiteManager

class ProjectRepository:
    def __init__(self, db: SQLiteManager):
        self.db = db

    def upsert(self, name: str, root_path: str) -> int:
        now = datetime.utcnow().isoformat()
        with self.db.connect() as conn:
            row = conn.execute('SELECT id FROM projects WHERE root_path = ?', (root_path,)).fetchone()
            if row:
                conn.execute('UPDATE projects SET name = ?, updated_at = ? WHERE id = ?', (name, now, row['id']))
                return int(row['id'])
            cur = conn.execute('INSERT INTO projects(name, root_path, created_at, updated_at) VALUES (?, ?, ?, ?)', (name, root_path, now, now))
            return int(cur.lastrowid)
