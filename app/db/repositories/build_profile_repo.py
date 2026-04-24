from datetime import datetime
from app.db.sqlite_manager import SQLiteManager
from app.models.build_config import BuildConfig

class BuildProfileRepository:
    def __init__(self, db: SQLiteManager):
        self.db = db

    def save(self, project_id: int, config: BuildConfig, profile_id: int | None = None) -> int:
        now = datetime.utcnow().isoformat()
        payload = config.to_payload()
        params = (
        project_id, config.profile_name, config.engine, config.target_platform, config.target_arch, config.python_path,
        config.entry_file, config.output_dir, payload, now)
        with self.db.connect() as conn:
            if profile_id:
                conn.execute(
                    '''UPDATE build_profiles SET project_id=?, profile_name=?, engine=?, target_platform=?, target_arch=?, python_path=?, entry_file=?, output_dir=?, config_json=?, updated_at=? WHERE id=?''',
                    params + (profile_id,))
                return profile_id
            cur = conn.execute(
                '''INSERT INTO build_profiles (project_id, profile_name, engine, target_platform, target_arch, python_path, entry_file, output_dir, config_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                params + (now,))
            return int(cur.lastrowid)

    def list_by_project(self, project_id: int) -> list[dict]:
        with self.db.connect() as conn:
            return [dict(r) for r in conn.execute('SELECT * FROM build_profiles WHERE project_id = ? ORDER BY updated_at DESC', (project_id,)).fetchall()]

    def load_config(self, profile_id: int) -> BuildConfig | None:
        with self.db.connect() as conn:
            row = conn.execute('SELECT config_json FROM build_profiles WHERE id = ?', (profile_id,)).fetchone()
            return BuildConfig.from_payload(row['config_json']) if row else None

    def delete(self, profile_id: int) -> None:
        with self.db.connect() as conn:
            conn.execute('DELETE FROM build_profiles WHERE id = ?', (profile_id,))
