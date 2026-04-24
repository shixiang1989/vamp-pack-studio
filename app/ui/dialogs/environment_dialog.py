from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QTextEdit, QPushButton, QHBoxLayout
)
from app.ui.dialogs.base_dialog import BaseConfigDialog


class EnvironmentDialog(BaseConfigDialog):
    def __init__(self, parent=None):
        super().__init__("运行环境检查", parent)
        self.env_service = None

    def set_env_service(self, env_service):
        """设置环境服务"""
        self.env_service = env_service

    def _setup_ui(self):
        from PySide6.QtWidgets import QDialogButtonBox

        layout = QVBoxLayout(self)

        # 环境状态显示
        self.env_status_text = QTextEdit()
        self.env_status_text.setReadOnly(True)
        layout.addWidget(self.env_status_text, 1)

        # 按钮区域
        buttons_layout = QHBoxLayout()

        self.install_pyinstaller_btn = QPushButton('安装 PyInstaller')
        self.install_pyinstaller_btn.clicked.connect(
            lambda: self._install_package('pyinstaller')
        )

        self.install_nuitka_btn = QPushButton('安装 Nuitka')
        self.install_nuitka_btn.clicked.connect(
            lambda: self._install_package('nuitka')
        )

        self.refresh_env_btn = QPushButton('刷新运行环境')
        self.refresh_env_btn.clicked.connect(self._refresh_environment)

        buttons_layout.addWidget(self.install_pyinstaller_btn)
        buttons_layout.addWidget(self.install_nuitka_btn)
        buttons_layout.addWidget(self.refresh_env_btn)
        buttons_layout.addStretch(1)

        layout.addLayout(buttons_layout)

        # 对话框按钮
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _refresh_environment(self):
        """刷新环境状态"""
        if not self.config or not self.env_service:
            return

        rows = self.env_service.environment_report(
            self.config.python_path,
            self.config.target_platform,
            self.config.compiler
        )

        text = '\n\n'.join(
            f'{name}: {state}\n  {detail}'
            for name, state, detail in rows
        )
        self.env_status_text.setPlainText(text)

    def _install_package(self, package_name: str):
        """安装包"""
        if not self.config or not self.env_service:
            return

        from PySide6.QtWidgets import QMessageBox
        import os

        python_path = self.config.python_path
        if not python_path or not os.path.exists(python_path):
            QMessageBox.warning(self, '安装依赖包', '请先选择有效的 Python 解释器！')
            return

        ok, output = self.env_service.install_module(python_path, package_name)

        # 显示结果
        self.env_status_text.append(f"\n\n=== 安装 {package_name} ===")
        self.env_status_text.append(output.strip())

        # 刷新环境状态
        self._refresh_environment()

        # 显示消息框
        QMessageBox.information(
            self,
            '安装依赖包',
            f"{package_name} 安装 {'成功' if ok else '失败'}！"
        )

    def _load_from_config(self):
        """从配置加载数据"""
        # 环境对话框不需要从config加载特定控件值
        # 但需要刷新环境状态
        self._refresh_environment()

    def _collect_changes(self) -> dict:
        """环境对话框不修改配置，只检查状态"""
        return {}