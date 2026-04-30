import os
from pathlib import Path

class ProjectService:
    def inspect(self, root_path: str) -> dict:
        root = Path(root_path)
        candidates: list[str] = []
        if root.exists():
            for pattern in ('*.py', 'src/*.py', 'app/*.py'):
                for file in root.glob(pattern):
                    if file.name.startswith('_'):
                        continue
                    candidates.append(str(file))
        preferred = [x for x in candidates if os.path.basename(x) in ('main.py', 'app.py', '__main__.py')]
        ordered = preferred + [x for x in candidates if x not in preferred]
        return {'name': root.name, 'entry_candidates': ordered}
