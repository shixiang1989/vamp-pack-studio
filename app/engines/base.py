from app.models.build_config import BuildConfig
class BasePackEngine:
    name = 'base'
    def validate(self, config: BuildConfig) -> list[str]:
        return []
    def build_command(self, config: BuildConfig) -> list[str]:
        raise NotImplementedError
