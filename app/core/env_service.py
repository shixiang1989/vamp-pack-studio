from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from app.utils.platform_utils import current_platform
from app.utils.subprocess_utils import run_kwargs


class EnvService:
    def detect_interpreters(self, project_root: str) -> list[dict]:
        found: list[dict] = []
        seen: set[str] = set()
        candidates: list[Path] = []

        if project_root:
            for name in ['.venv', 'venv']:
                candidates.append(
                    Path(project_root)
                    / name
                    / ('Scripts/python.exe' if current_platform() == 'windows' else 'bin/python')
                )

        conda_prefix = os.environ.get('CONDA_PREFIX')
        if conda_prefix:
            candidates.append(
                Path(conda_prefix) / ('python.exe' if current_platform() == 'windows' else 'bin/python')
            )

        candidates.append(Path(sys.executable))

        for name in ('python', 'python3', 'py'):
            path = shutil.which(name)
            if path:
                candidates.append(Path(path))

        for path in candidates:
            try:
                resolved = str(path.resolve())
            except Exception:
                resolved = str(path)

            if resolved in seen or not path.exists():
                continue

            seen.add(resolved)
            found.append(self._probe_python(resolved, project_root))

        return found

    @staticmethod
    def _probe_python(path: str, project_root: str) -> dict:
        version = 'Unknown'
        env_type = 'system'
        recommended = False

        try:
            out = subprocess.run(
                [path, '--version'],
                capture_output=True,
                text=True,
                timeout=5,
                **run_kwargs(),
            )
            version = (out.stdout or out.stderr).strip()
        except Exception:
            pass

        norm = path.lower()
        if '.venv' in norm or '/venv/' in norm or '\\venv\\' in norm:
            env_type = 'venv'
            recommended = True
        elif 'conda' in norm or 'miniconda' in norm:
            env_type = 'conda'

        if path == sys.executable:
            recommended = True

        if project_root and norm.startswith(project_root.lower()):
            recommended = True

        return {
            'path': path,
            'version': version,
            'type': env_type,
            'recommended': recommended,
        }

    @staticmethod
    def module_installed(python_path: str, module_name: str) -> bool:
        return subprocess.run(
            [python_path, '-c', f'import {module_name}'],
            capture_output=True,
            text=True,
            **run_kwargs(),
        ).returncode == 0

    @staticmethod
    def install_module(python_path: str, package_name: str) -> tuple[bool, str]:
        result = subprocess.run(
            [python_path, '-m', 'pip', 'install', package_name],
            capture_output=True,
            text=True,
            **run_kwargs(),
        )
        return result.returncode == 0, result.stdout + result.stderr

    @staticmethod
    def compiler_check(compiler: str, target_platform: str) -> tuple[bool, str]:
        compiler = (compiler or '').strip().lower()

        if target_platform == 'macos':
            if compiler in ('', 'clang'):
                return (True, 'clang found') if shutil.which('clang') else (
                    False,
                    'clang not found. Install Xcode Command Line Tools.',
                )
            if compiler == 'gcc':
                return (True, 'gcc found') if shutil.which('gcc') else (
                    False,
                    'gcc not found.',
                )
            return False, f'{compiler} not supported on macOS.'

        if target_platform == 'windows':
            if compiler == 'gcc':
                return (True, 'gcc found') if shutil.which('gcc') else (False, 'gcc not found.')
            if compiler == 'clang':
                return (True, 'clang found') if shutil.which('clang') else (False, 'clang not found.')
            if compiler in ('', 'msvc'):
                return (True, 'MSVC found') if (shutil.which('cl') or shutil.which('cl.exe')) else (
                    False,
                    'MSVC not found. Install Visual Studio Build Tools.',
                )
            return False, f'{compiler} not found.'

        if compiler == 'gcc':
            return (True, 'gcc found') if shutil.which('gcc') else (
                False,
                'gcc not found. Install build-essential.',
            )
        if compiler == 'clang':
            return (True, 'clang found') if shutil.which('clang') else (
                False,
                'clang not found. Install clang.',
            )

        if shutil.which('gcc'):
            return True, 'gcc found'
        if shutil.which('clang'):
            return True, 'clang found'
        return False, 'No C compiler found. Install build-essential or clang.'

    @staticmethod
    def install_requirements(python_path: str, project_root: str) -> tuple[bool, str]:
        req = os.path.join(project_root, 'requirements.txt')
        if os.path.exists(req):
            result = subprocess.run(
                [python_path, '-m', 'pip', 'install', '-r', req],
                capture_output=True,
                text=True,
                **run_kwargs(),
            )
            return result.returncode == 0, result.stdout + result.stderr
        return True, 'No requirements.txt found; skipped.'

    def environment_report(self, python_path: str, target_platform: str, preferred_compiler: str):
        if not python_path or not os.path.exists(python_path):
            return [('Python', 'missing', 'Select a valid interpreter.')]

        okc, msgc = self.compiler_check(preferred_compiler, target_platform)
        return [
            ('Python', 'ok', python_path),
            (
                'PyInstaller',
                'ok' if self.module_installed(python_path, 'PyInstaller') else 'missing',
                'Required for PyInstaller engine',
            ),
            (
                'Nuitka',
                'ok' if self.module_installed(python_path, 'nuitka') else 'missing',
                'Required for Nuitka engine',
            ),
            ('Compiler', 'ok' if okc else 'warning', msgc),
        ]

    def validate_nuitka_compiler_environment(
        self,
        python_path: str,
        target_platform: str,
        compiler: str | None = None,
    ) -> tuple[bool, str]:
        """Check whether the selected Nuitka compiler environment is usable.

        This keeps the original functional intent, but fixes the previous logic bug:
        the old code parsed environment_report() looking for rows named MSVC/GCC/LLVM,
        while the report only exposes a single 'Compiler' row.
        """
        if not python_path or not os.path.exists(python_path):
            return False, '当前未选择有效的 Python 解释器。'

        ok, compiler_message = self.compiler_check(compiler or '', target_platform)
        if ok:
            return True, f'已检测到可用编译器：{compiler_message}'

        rows = self.environment_report(python_path, target_platform, compiler or '')
        details = '\n\n'.join(f'{name}: {state}\n  {detail}' for name, state, detail in rows)
        return False, (
            '当前选择了 Nuitka，但未检测到可用编译器。\n\n'
            '请至少安装以下一种：\n'
            '- MSVC\n'
            '- GCC\n'
            '- LLVM/Clang\n\n'
            '可在“运行环境检查”弹窗中安装。\n\n'
            '当前环境明细：\n'
            f'{details}'
        )
