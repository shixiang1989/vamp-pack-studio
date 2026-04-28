from __future__ import annotations
import os, shutil, subprocess, sys
from pathlib import Path
from app.utils.platform_utils import current_platform

class EnvService:
    def detect_interpreters(self, project_root: str) -> list[dict]:
        found, seen, candidates = [], set(), []
        if project_root:
            for name in ['.venv', 'venv']:
                candidates.append(Path(project_root) / name / ('Scripts/python.exe' if current_platform() == 'windows' else 'bin/python'))
        conda_prefix = os.environ.get('CONDA_PREFIX')
        if conda_prefix:
            candidates.append(Path(conda_prefix) / ('python.exe' if current_platform() == 'windows' else 'bin/python'))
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
        version, env_type, recommended = 'Unknown', 'system', False
        try:
            out = subprocess.run([path, '--version'], capture_output=True, text=True, timeout=5)
            version = (out.stdout or out.stderr).strip()
        except Exception:
            pass
        norm = path.lower()
        if '.venv' in norm or '/venv/' in norm or '\\venv\\' in norm:
            env_type, recommended = 'venv', True
        elif 'conda' in norm or 'miniconda' in norm:
            env_type = 'conda'
        if path == sys.executable:
            recommended = True
        if project_root and norm.startswith(project_root.lower()):
            recommended = True
        return {'path': path, 'version': version, 'type': env_type, 'recommended': recommended}

    @staticmethod
    def module_installed(python_path: str, module_name: str) -> bool:
        return subprocess.run([python_path, '-c', f'import {module_name}'], capture_output=True, text=True).returncode == 0

    @staticmethod
    def install_module(python_path: str, package_name: str) -> tuple[bool, str]:
        result = subprocess.run([python_path, '-m', 'pip', 'install', package_name], capture_output=True, text=True)
        return result.returncode == 0, result.stdout + result.stderr

    @staticmethod
    def compiler_check(compiler: str, target_platform: str) -> tuple[bool, str]:
        if target_platform == 'macos':
            return (True, 'clang found') if shutil.which('clang') else (False, 'clang not found. Install Xcode Command Line Tools.')
        if target_platform == 'windows':
            if compiler == 'gcc' and shutil.which('gcc'):
                return True, 'gcc found'
            if compiler in ('', 'msvc'):
                return (True, 'MSVC found') if (shutil.which('cl') or shutil.which('cl.exe')) else (False, 'MSVC not found. Install Visual Studio Build Tools.')
            if compiler == 'clang' and shutil.which('clang'):
                return True, 'clang found'
            return False, f'{compiler or "compiler"} not found.'
        return (True, 'compiler found') if (shutil.which('gcc') or shutil.which('clang')) else (False, 'No C compiler found. Install build-essential or clang.')

    @staticmethod
    def install_requirements(python_path: str, project_root: str) -> tuple[bool, str]:
        req = os.path.join(project_root, 'requirements.txt')
        if os.path.exists(req):
            result = subprocess.run([python_path, '-m', 'pip', 'install', '-r', req], capture_output=True, text=True)
            return result.returncode == 0, result.stdout + result.stderr
        return True, 'No requirements.txt found; skipped.'

    def environment_report(self, python_path: str, target_platform: str, preferred_compiler: str):
        if not python_path or not os.path.exists(python_path):
            return [('Python', 'missing', 'Select a valid interpreter.')]
        okc, msgc = self.compiler_check(preferred_compiler, target_platform)
        return [
            ('Python', 'ok', python_path),
            ('PyInstaller', 'ok' if self.module_installed(python_path, 'PyInstaller') else 'missing', 'Required for PyInstaller engine'),
            ('Nuitka', 'ok' if self.module_installed(python_path, 'nuitka') else 'missing', 'Required for Nuitka engine'),
            ('Compiler', 'ok' if okc else 'warning', msgc),
        ]

    def validate_nuitka_compiler_environment(
            self,
            python_path: str,
            target_platform: str,
            compiler: str | None = None,
    ) -> tuple[bool, str]:
        """
        检查 Nuitka 所需编译器环境。
        规则：
        - Windows / macOS 下，至少存在一种可用编译器：
          MSVC / GCC / LLVM(Clang)
        """
        rows = self.environment_report(
            python_path,
            target_platform,
            compiler
        )

        compiler_names = {'MSVC', 'GCC', 'LLVM', 'Clang'}
        available = []
        details = []

        for name, state, detail in rows:
            details.append(f'{name}: {state}\n  {detail}')

            state_text = str(state).strip().lower()
            if name in compiler_names and (
                    state is True
                    or state_text in ('ok', '已安装', '可用', 'true', '1', 'yes')
            ):
                available.append(name)

        if available:
            return True, f'已检测到可用编译器：{"、".join(available)}'

        return False, (
                '当前选择了 Nuitka，但未检测到可用编译器。\n\n'
                '请至少安装以下一种：\n'
                '- MSVC\n'
                '- GCC\n'
                '- LLVM/Clang\n\n'
                '可在“运行环境检查”弹窗中安装。\n\n'
                '当前环境明细：\n'
                + '\n\n'.join(details)
        )