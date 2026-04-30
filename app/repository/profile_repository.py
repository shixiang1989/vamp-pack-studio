import sqlite3
import json
from dataclasses import asdict
from app.models.build_config import BuildConfig


class ProfileRepository:
    def __init__(self, db_path="vamp_pack.db"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self._init_db()

    def _init_db(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                profile_name TEXT,
                engine TEXT,
                target_platform TEXT,
                config_data TEXT  -- 存储 JSON 化的完整配置
            )
        """)
        self.conn.commit()

    def save(self, project_id, config, profile_id=None):
        # 将数据类转换为 JSON 字符串
        config_json = json.dumps(asdict(config))

        if profile_id:
            self.conn.execute("""
                UPDATE profiles SET profile_name=?, engine=?, target_platform=?, config_data=? 
                WHERE id=?""",
                              (config.profile_name, config.engine, config.target_platform, config_json, profile_id))
        else:
            cursor = self.conn.execute("""
                INSERT INTO profiles (project_id, profile_name, engine, target_platform, config_data)
                VALUES (?, ?, ?, ?, ?)""",
                                       (project_id, config.profile_name, config.engine, config.target_platform,
                                        config_json))
            profile_id = cursor.lastrowid
        self.conn.commit()
        return profile_id

    def list_by_project(self, project_id):
        cursor = self.conn.execute(
            "SELECT id, profile_name, engine, target_platform FROM profiles WHERE project_id = ?", (project_id,))
        return [{"id": r[0], "profile_name": r[1], "engine": r[2], "target_platform": r[3]} for r in cursor.fetchall()]

    def load_config(self, profile_id):
        row = self.conn.execute("SELECT config_data FROM profiles WHERE id = ?", (profile_id,)).fetchone()
        if row:
            data = json.loads(row[0])
            return BuildConfig(**data)  # 重新实例化为对象
        return None
