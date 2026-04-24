from __future__ import annotations
from PySide6.QtWidgets import QVBoxLayout, QTextEdit
from app.ui.dialogs.base_dialog import BaseConfigDialog


class HelpDialog(BaseConfigDialog):
    def __init__(self, parent=None):
        super().__init__("使用帮助", parent)

    def _setup_ui(self):
        from PySide6.QtWidgets import QDialogButtonBox

        layout = QVBoxLayout(self)

        # 帮助文本
        help_text = QTextEdit()
        help_text.setReadOnly(True)
        help_text.setPlainText("""VampPack Studio 使用指南

基本流程：
1. 选择项目根目录与程序入口文件。
2. 选用项目对应的 Python 解释器。
3. 向该解释器安装 PyInstaller 或 Nuitka。
4. 若使用 Nuitka，还需安装编译器工具链。
5. 打包前先运行前置检测。

打包引擎说明：
• PyInstaller：操作简易，适合大多数Python程序。
• Nuitka：功能高阶，可将Python编译为C代码，性能更好，但需要编译器环境。

配置说明：
• 左侧面板：主要配置区域，包含项目、打包模式、操作和配置方案。
• 弹窗配置：点击菜单栏的"配置"菜单，可以打开各个配置弹窗进行详细设置。
• 多窗口操作：可以同时打开多个配置弹窗，方便对比和配置。

注意事项：
• 确保Python解释器路径正确。
• 跨平台打包时，注意目标平台与当前系统的兼容性。
• 签名和公证功能需要相应的证书和开发者账号。

快捷键：
• Ctrl+S: 保存配置方案
• Ctrl+E: 导出打包命令
• F5: 刷新环境状态

常见问题：
1. 打包失败：检查Python环境、依赖包和编译器。
2. 文件过大：尝试使用单文件模式，排除不必要的模块。
3. 运行报错：检查隐式导入模块是否正确添加。

更多帮助请参考官方文档。""")

        layout.addWidget(help_text, 1)

        # 按钮
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load_from_config(self):
        """帮助对话框不需要加载配置"""
        pass

    def _collect_changes(self) -> dict:
        """帮助对话框不修改配置"""
        return {}