from app.engines.base import BasePackEngine
from app.models.build_config import BuildConfig
from app.utils.platform_utils import path_sep_for_add_data

class PyInstallerEngine(BasePackEngine):
    name = 'pyinstaller'
    def build_command(self, config: BuildConfig) -> list[str]:
        cmd = [config.python_path, '-m', 'PyInstaller', config.entry_file]
        cmd += ['--name', config.app_name or config.project_name or 'app']
        cmd += ['--distpath', config.output_dir]
        if config.clean:
            cmd.append('--clean')
        if config.noconfirm:
            cmd.append('--noconfirm')
        cmd.append('--onefile' if config.onefile else '--onedir')
        cmd.append('--console' if config.console else '--windowed')
        if config.icon_path:
            cmd += ['--icon', config.icon_path]
        for item in config.hidden_imports:
            cmd += ['--hidden-import', item]
        for item in config.exclude_modules:
            cmd += ['--exclude-module', item]
        sep = path_sep_for_add_data()
        for item in config.data_files:
            cmd += ['--add-data', f'{item.source}{sep}{item.target}']
        for item in config.binary_files:
            cmd += ['--add-binary', f'{item.source}{sep}{item.target}']
        cmd.extend(config.custom_args)
        return cmd
