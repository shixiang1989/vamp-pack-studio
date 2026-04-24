from pathlib import Path
import os
from app.models.build_config import DataMapping

def ensure_dir(path: str) -> None:
    if path:
        Path(path).mkdir(parents=True, exist_ok=True)


def auto_detect_resource_dirs(project_root: str, exclude_dirs=None) -> list[DataMapping]:
    """
    自动识别项目资源文件夹：
    - source: 项目根目录 + 文件夹路径（绝对路径）
    - target: 相对路径
    """
    if exclude_dirs is None:
        exclude_dirs = {'.git', '.venv', 'venv', '__pycache__', 'build', 'dist', '.idea', '.vscode'}

    resource_mappings = []

    for root, dirs, files in os.walk(project_root):
        dirs[:] = [d for d in dirs if d not in exclude_dirs and not d.startswith('.')]
        for d in dirs:
            full_path = os.path.join(root, d)
            if not os.path.exists(os.path.join(full_path, '__init__.py')):
                rel_path = os.path.relpath(full_path, project_root).replace('\\', '/')
                resource_mappings.append(
                    DataMapping(source=os.path.join(project_root, rel_path), target=rel_path)
                )
    return resource_mappings