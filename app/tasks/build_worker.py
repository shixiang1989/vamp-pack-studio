from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from app.core.build_service import BuildService
from app.core.env_service import EnvService
from app.core.error_analyzer import ErrorAnalyzer
from app.core.sign_service import SignService
from app.core.validation_service import ValidationService
from app.models.build_config import BuildConfig
from app.utils import ensure_dir
from app.utils.subprocess_utils import popen_kwargs


class BuildWorker(QObject):
    log = Signal(str)
    stage = Signal(str, int)
    finished = Signal(bool, dict)

    def __init__(self, config: BuildConfig):
        super().__init__()
        self.config = config
        self._cancelled = False
        self._process = None
        self.env_service = EnvService()
        self.validation = ValidationService(self.env_service)
        self.build_service = BuildService()
        self.sign_service = SignService()
        self.analyzer = ErrorAnalyzer()

    @Slot()
    def run(self):
        started_at = time.time()
        try:
            self.stage.emit('Environment check', 10)
            errors = self.validation.validate(
                self.config,
                allow_cross_platform_save=False,
            ) + self.sign_service.validate_environment(self.config)
            if errors:
                self.finished.emit(False, {'errors': errors, 'log': '\n'.join(errors)})
                return

            self.stage.emit('Dependency install', 20)
            if self.config.auto_install_deps:
                ok, msg = self.env_service.install_requirements(self.config.python_path, self.config.project_root)
                if msg.strip():
                    self.log.emit(msg.strip())
                if not ok:
                    self.finished.emit(False, {'errors': ['Dependency installation failed.'], 'log': msg})
                    return

            self.stage.emit('Command generation', 35)
            cmd = self.build_service.build_command(self.config)
            command_text = ' '.join(cmd)
            self.log.emit('[INFO] Executing: ' + command_text)

            ensure_dir(self.config.output_dir)
            self.stage.emit('Building', 55)
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                cwd=self.config.project_root or None,
                **popen_kwargs(),
            )

            full_log: list[str] = []
            assert self._process.stdout is not None
            for line in self._process.stdout:
                if self._cancelled:
                    self._terminate_process()
                    self.finished.emit(False, {'errors': ['Build cancelled by user.'], 'log': ''.join(full_log)})
                    return
                full_log.append(line)
                self.log.emit(line.rstrip())

            return_code = self._process.wait()
            logs = ''.join(full_log)
            if return_code != 0:
                label, suggestion = self.analyzer.analyze(logs)
                self.finished.emit(False, {'errors': [f'{label}: {suggestion}'], 'log': logs})
                return

            self.stage.emit('Collecting artifacts', 80)
            artifact = self._guess_artifact_path()
            artifact_size = self._measure_artifact_size(artifact)

            if self.config.signing.enabled and artifact:
                self.stage.emit('Signing', 88)
                ok, sign_log = self.sign_service.sign_artifact(artifact, self.config)
                if sign_log.strip():
                    self.log.emit(sign_log.strip())
                if not ok:
                    self.finished.emit(False, {'errors': ['Signing failed.'], 'log': logs + '\n' + sign_log})
                    return

                if self.config.target_platform == 'macos' and self.config.signing.notarization_enabled:
                    self.stage.emit('Notarizing', 94)
                    ok, notarize_log = self.sign_service.notarize(artifact, self.config)
                    if notarize_log.strip():
                        self.log.emit(notarize_log.strip())
                    if not ok:
                        self.finished.emit(False, {'errors': ['Notarization failed.'], 'log': logs + '\n' + notarize_log})
                        return

            self.stage.emit('Done', 100)
            self.finished.emit(
                True,
                {
                    'artifact_path': artifact,
                    'artifact_size': artifact_size,
                    'seconds': round(time.time() - started_at, 2),
                    'log': logs,
                    'command': command_text,
                },
            )
        except Exception as exc:
            self.finished.emit(False, {'errors': [str(exc)], 'log': str(exc)})

    def cancel(self) -> None:
        self._cancelled = True
        self._terminate_process()

    def _terminate_process(self) -> None:
        if self._process and self._process.poll() is None:
            self._process.terminate()

    def _guess_artifact_path(self) -> str:
        base = Path(self.config.output_dir)
        app_name = self.config.app_name or self.config.project_name or Path(self.config.entry_file).stem

        if self.config.target_platform == 'windows':
            exe = base / f'{app_name}.exe'
            if exe.exists():
                return str(exe)
        elif self.config.target_platform == 'macos':
            app = base / f'{app_name}.app'
            if app.exists():
                return str(app)

        if base.exists():
            direct_match = base / app_name
            if direct_match.exists():
                return str(direct_match)
            for item in sorted(base.iterdir(), key=lambda p: p.name.lower()):
                return str(item)
        return ''

    def _measure_artifact_size(self, artifact_path: str) -> int:
        if not artifact_path or not os.path.exists(artifact_path):
            return 0
        if os.path.isfile(artifact_path):
            return os.path.getsize(artifact_path)
        total = 0
        for dirpath, _, filenames in os.walk(artifact_path):
            for filename in filenames:
                fp = os.path.join(dirpath, filename)
                if os.path.exists(fp):
                    total += os.path.getsize(fp)
        return total
