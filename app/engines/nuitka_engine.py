from app.engines.base import BasePackEngine
from app.models.build_config import BuildConfig

class NuitkaEngine(BasePackEngine):
    name = 'nuitka'
    def build_command(self, config: BuildConfig) -> list[str]:
        cmd = [config.python_path, '-m', 'nuitka', config.entry_file]
        if config.standalone:
            cmd.append('--standalone')
        if config.onefile:
            cmd.append('--onefile')
        if not config.console:
            if config.target_platform == 'windows':
                cmd.append('--windows-disable-console')
            elif config.target_platform == 'macos':
                cmd.append('--macos-create-app-bundle')
        if config.output_dir:
            cmd.append(f'--output-dir={config.output_dir}')
        if config.app_name:
            cmd.append(f'--output-filename={config.app_name}')
        if config.icon_path:
            if config.target_platform == 'windows':
                cmd.append(f'--windows-icon-from-ico={config.icon_path}')
            elif config.target_platform == 'macos':
                cmd.append(f'--macos-app-icon={config.icon_path}')
        if config.compiler == 'clang':
            cmd.append('--clang')
        elif config.compiler == 'msvc':
            cmd.append('--msvc=latest')
        elif config.compiler == 'gcc':
            cmd.append('--mingw64')
        if config.lto:
            cmd.append('--lto=yes')
        for plugin in config.plugins:
            cmd.append(f'--enable-plugin={plugin}')
        for item in config.data_files:
            cmd.append(f'--include-data-dir={item.source}={item.target}')
        cmd.extend(config.custom_args)
        return cmd
