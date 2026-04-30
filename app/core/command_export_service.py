from app.core.build_service import BuildService
from app.models.build_config import BuildConfig

class CommandExportService:
    def __init__(self):
        self.build_service = BuildService()
    def export(self, config: BuildConfig) -> str:
        return self.build_service.export_command(config)
