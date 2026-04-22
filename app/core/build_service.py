from app.engines.nuitka_engine import NuitkaEngine
from app.engines.pyinstaller_engine import PyInstallerEngine
from app.models.build_config import BuildConfig
from app.utils.command_utils import render_command

class BuildService:
    def get_engine(self, name: str):
        return NuitkaEngine() if name == 'nuitka' else PyInstallerEngine()
    def build_command(self, config: BuildConfig) -> list[str]:
        return self.get_engine(config.engine).build_command(config)
    def export_command(self, config: BuildConfig) -> str:
        return render_command(self.build_command(config))
