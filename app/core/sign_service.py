import os
import shutil
import subprocess

from app.models.build_config import BuildConfig
from app.utils.subprocess_utils import run_kwargs


class SignService:
    def validate_environment(self, config: BuildConfig) -> list[str]:
        errors = []
        if not config.signing.enabled:
            return errors

        if config.target_platform == 'windows':
            tool = config.signing.sign_tool_path or shutil.which('signtool') or shutil.which('signtool.exe')
            if not tool:
                errors.append('signtool not found for Windows signing.')
        elif config.target_platform == 'macos':
            if not shutil.which('codesign'):
                errors.append('codesign not found for macOS signing.')
            if config.signing.notarization_enabled and not shutil.which('xcrun'):
                errors.append('xcrun not found for notarization.')

        return errors

    def sign_artifact(self, artifact_path: str, config: BuildConfig) -> tuple[bool, str]:
        if not config.signing.enabled:
            return True, 'Signing disabled.'

        if config.target_platform == 'windows':
            tool = config.signing.sign_tool_path or shutil.which('signtool') or shutil.which('signtool.exe')
            cmd = [tool, 'sign', '/f', config.signing.certificate_path]
            if config.signing.certificate_password:
                cmd += ['/p', config.signing.certificate_password]
            if config.signing.timestamp_server:
                cmd += ['/tr', config.signing.timestamp_server, '/td', 'sha256']
            cmd += ['/fd', 'sha256', artifact_path]
        else:
            cmd = ['codesign', '--force', '--deep', '--sign', config.signing.developer_id]
            if config.signing.entitlements_path and os.path.exists(config.signing.entitlements_path):
                cmd += ['--entitlements', config.signing.entitlements_path]
            cmd.append(artifact_path)

        result = subprocess.run(cmd, capture_output=True, text=True, **run_kwargs())
        return result.returncode == 0, result.stdout + result.stderr

    def notarize(self, artifact_path: str, config: BuildConfig) -> tuple[bool, str]:
        if not config.signing.notarization_enabled:
            return True, 'Notarization disabled.'
        if config.target_platform != 'macos':
            return False, 'Notarization is only supported for macOS.'

        cmd = [
            'xcrun',
            'notarytool',
            'submit',
            artifact_path,
            '--apple-id', config.signing.apple_id,
            '--team-id', config.signing.apple_team_id,
            '--password', config.signing.apple_app_password,
            '--wait',
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, **run_kwargs())
        if result.returncode != 0:
            return False, result.stdout + result.stderr

        staple = subprocess.run(
            ['xcrun', 'stapler', 'staple', artifact_path],
            capture_output=True,
            text=True,
            **run_kwargs(),
        )
        return staple.returncode == 0, result.stdout + result.stderr + '\n' + staple.stdout + staple.stderr
