from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QFormLayout, QLineEdit, QComboBox, QCheckBox,
    QPushButton, QHBoxLayout, QFileDialog
)
from app.ui.dialogs.base_dialog import BaseConfigDialog
from app.utils.platform_utils import current_platform


class SettingsDialog(BaseConfigDialog):
    def __init__(self, parent=None):
        super().__init__("应用设置", parent)

    def _setup_ui(self):
        from PySide6.QtWidgets import QVBoxLayout, QDialogButtonBox

        layout = QVBoxLayout(self)

        form_widget = QWidget()
        form_layout = QFormLayout(form_widget)

        # 默认输出目录
        self.default_output_edit = QLineEdit()
        btn_output = QPushButton('浏览')
        btn_output.clicked.connect(self._choose_output_dir)
        row_output = QHBoxLayout()
        row_output.addWidget(self.default_output_edit, 1)
        row_output.addWidget(btn_output)
        form_layout.addRow('默认输出目录', row_output)

        # 默认打包引擎
        self.default_engine_combo = QComboBox()
        self.default_engine_combo.addItems(['pyinstaller', 'nuitka'])
        form_layout.addRow('默认打包引擎', self.default_engine_combo)

        # 默认目标平台
        self.default_target_combo = QComboBox()
        self.default_target_combo.addItems(['windows', 'macos', 'linux'])
        form_layout.addRow('默认目标平台', self.default_target_combo)

        # 默认自动安装依赖
        self.default_auto_install_check = QCheckBox('默认开启自动安装依赖')
        form_layout.addRow('', self.default_auto_install_check)

        layout.addWidget(form_widget)

        # 按钮
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Apply |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(self.apply_changes)
        layout.addWidget(buttons)

    def _choose_output_dir(self):
        """选择输出目录"""
        path = QFileDialog.getExistingDirectory(
            self,
            '选择默认输出目录',
            self.default_output_edit.text()
        )
        if path:
            self.default_output_edit.setText(path)

    def _load_from_config(self):
        """设置对话框不从BuildConfig加载，从Settings加载"""
        # 这个方法在SettingsDialog中不适用
        # 设置应该从SettingsRepository加载
        pass

    def load_settings(self, settings_repo):
        """从设置仓库加载设置"""
        self.default_output_edit.setText(
            settings_repo.get('default_output_dir', '')
        )
        self.default_engine_combo.setCurrentText(
            settings_repo.get('default_engine', 'pyinstaller')
        )
        self.default_target_combo.setCurrentText(
            settings_repo.get('default_target', current_platform())
        )
        self.default_auto_install_check.setChecked(
            settings_repo.get('default_auto_install', '1') == '1'
        )

    def _collect_changes(self) -> dict:
        """收集设置变化"""
        # 设置对话框修改的是应用设置，不是BuildConfig
        # 所以返回空字典，由MainWindow处理设置保存
        return {}

    def get_settings(self) -> dict:
        """获取设置值"""
        return {
            'default_output_dir': self.default_output_edit.text().strip(),
            'default_engine': self.default_engine_combo.currentText(),
            'default_target': self.default_target_combo.currentText(),
            'default_auto_install': '1' if self.default_auto_install_check.isChecked() else '0',
        }