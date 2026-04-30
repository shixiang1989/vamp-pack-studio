import os
from app.core.env_service import EnvService
from app.models.build_config import BuildConfig
from app.utils.command_utils import validate_custom_args
from app.utils.platform_utils import current_platform

class ValidationService:
    def __init__(self, env_service: EnvService):
        self.env_service = env_service
    def validate(self, config: BuildConfig, allow_cross_platform_save: bool = True) -> list[str]:
        errors = []
        if not config.project_root:
            errors.append('需要指定项目根目录！')
        if not config.entry_file or not os.path.exists(config.entry_file):
            errors.append('需要选择有效的入口文件！')
        if not config.python_path or not os.path.exists(config.python_path):
            errors.append('需要选择有效的 Python 解释器！')
        if not config.output_dir:
            errors.append('需要指定输出目录！')
        if not allow_cross_platform_save and current_platform() != config.target_platform:
            errors.append('当前操作系统与目标平台不匹配。允许保存 / 导出配置，禁止执行打包！')
        if config.engine == 'pyinstaller' and config.python_path and os.path.exists(config.python_path):
            if not self.env_service.module_installed(config.python_path, 'PyInstaller'):
                errors.append('所选 Python 环境中未安装 PyInstaller！')
        if config.engine == 'nuitka' and config.python_path and os.path.exists(config.python_path):
            if not self.env_service.module_installed(config.python_path, 'nuitka'):
                errors.append('所选 Python 环境中未安装 Nuitka！')
            ok, msg = self.env_service.compiler_check(config.compiler, config.target_platform)
            if not ok:
                errors.append(msg)
        if config.icon_path and not os.path.exists(config.icon_path):
            errors.append('图标文件不存在！')
        errors.extend(validate_custom_args(config.custom_args))
        if config.signing.enabled:
            if config.target_platform == 'windows' and not config.signing.certificate_path:
                errors.append('Windows 程序签名需要指定证书路径！')
            if config.target_platform == 'macos' and not config.signing.developer_id:
                errors.append('macOS 程序签名需要开发者证书 ID！')
        return errors
