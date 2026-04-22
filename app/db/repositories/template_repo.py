from datetime import datetime
from app.db.sqlite_manager import SQLiteManager
from app.models.build_config import BuildConfig

BUILTIN_TEMPLATES = {
    'Simple Script': BuildConfig(profile_name='Simple Script', onefile=True, console=True),
    'GUI App': BuildConfig(profile_name='GUI App', console=False, onefile=True),
    'Debug Mode': BuildConfig(profile_name='Debug Mode', console=True, onefile=False, clean=False),
    'High Compression': BuildConfig(profile_name='High Compression', console=False, onefile=True, lto=True),
}

class TemplateRepository:
    def __init__(self, db: SQLiteManager):
        self.db = db
        self._ensure_builtin()
    def _ensure_builtin(self) -> None:
        with self.db.connect() as conn:
            for name, config in BUILTIN_TEMPLATES.items():
                exists = conn.execute('SELECT id FROM templates WHERE name = ?', (name,)).fetchone()
                if exists:
                    continue
                now = datetime.utcnow().isoformat()
                conn.execute('INSERT INTO templates(name, engine, target_platform, config_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)', (name, config.engine, config.target_platform, config.to_payload(), now, now))
    def list_all(self) -> list[dict]:
        with self.db.connect() as conn:
            return [dict(r) for r in conn.execute('SELECT * FROM templates ORDER BY name ASC').fetchall()]
    def load_config(self, template_id: int) -> BuildConfig | None:
        with self.db.connect() as conn:
            row = conn.execute('SELECT config_json FROM templates WHERE id = ?', (template_id,)).fetchone()
            return BuildConfig.from_payload(row['config_json']) if row else None
