from __future__ import annotations
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QVBoxLayout, QDialogButtonBox
from app.models.build_config import BuildConfig


class BaseConfigDialog(QDialog):
    """配置弹窗基类"""
    configUpdated = Signal(dict)  # 配置更新信号

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(600, 500)
        # 使窗口可最小化、可调整大小、可独立存在
        self.setWindowFlags(
            self.windowFlags() |
            Qt.WindowType.WindowMinMaxButtonsHint |
            Qt.WindowType.Window
        )

        self.config = None
        self._setup_ui()

    def _setup_ui(self):
        """子类需要重写此方法以设置UI"""
        raise NotImplementedError

    def load_config(self, config: BuildConfig):
        """加载配置到弹窗"""
        self.config = config
        self._load_from_config()

    def _load_from_config(self):
        """子类需要重写此方法以从config加载数据"""
        raise NotImplementedError

    def _collect_changes(self) -> dict:
        """子类需要重写此方法以收集控件变化"""
        raise NotImplementedError

    def apply_changes(self):
        """应用更改并发射信号"""
        if self.config:
            changes = self._collect_changes()
            if changes:
                self.configUpdated.emit(changes)

    def accept(self):
        """确定按钮点击事件"""
        self.apply_changes()
        super().accept()