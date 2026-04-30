from app.db.sqlite_manager import SQLiteManager
class SettingsRepository:
    def __init__(self, db: SQLiteManager):
        self.db = db
    def get(self, key: str, default: str = '') -> str:
        with self.db.connect() as conn:
            row = conn.execute('SELECT value FROM app_settings WHERE key = ?', (key,)).fetchone()
            return row['value'] if row else default
    def set(self, key: str, value: str) -> None:
        with self.db.connect() as conn:
            conn.execute('INSERT INTO app_settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value', (key, value))
