from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QFormLayout, QLineEdit, QCheckBox, QPushButton,
    QHBoxLayout, QFileDialog
)
from app.ui.dialogs.base_dialog import BaseConfigDialog


class SigningConfigDialog(BaseConfigDialog):
    def __init__(self, parent=None):
        super().__init__("程序签名设置", parent)

    def _setup_ui(self):
        from PySide6.QtWidgets import QVBoxLayout, QDialogButtonBox

        layout = QVBoxLayout(self)

        form_widget = QWidget()
        form_layout = QFormLayout(form_widget)

        # 启用签名
        self.sign_enable_check = QCheckBox('启用程序签名')
        self.sign_enable_check.toggled.connect(self._on_sign_enabled_changed)
        form_layout.addRow('', self.sign_enable_check)

        # 保存密钥
        self.persist_secret_check = QCheckBox('允许密钥信息保存至配置方案')
        form_layout.addRow('', self.persist_secret_check)

        # 签名工具路径
        self.sign_tool_edit = QLineEdit()
        btn_tool = QPushButton('浏览')
        btn_tool.clicked.connect(lambda: self._choose_file(self.sign_tool_edit, '选择签名工具'))
        row_tool = QHBoxLayout()
        row_tool.addWidget(self.sign_tool_edit, 1)
        row_tool.addWidget(btn_tool)
        form_layout.addRow('签名工具路径', row_tool)

        # 证书路径
        self.cert_path_edit = QLineEdit()
        btn_cert = QPushButton('浏览')
        btn_cert.clicked.connect(
            lambda: self._choose_file(self.cert_path_edit, '选择证书文件', '证书文件 (*.pfx *.p12)'))
        row_cert = QHBoxLayout()
        row_cert.addWidget(self.cert_path_edit, 1)
        row_cert.addWidget(btn_cert)
        form_layout.addRow('证书路径', row_cert)

        # 证书密码
        self.cert_pass_edit = QLineEdit()
        self.cert_pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form_layout.addRow('证书密码', self.cert_pass_edit)

        # 时间戳服务器
        self.timestamp_edit = QLineEdit()
        self.timestamp_edit.setPlaceholderText("例如: http://timestamp.digicert.com")
        form_layout.addRow('时间戳服务器', self.timestamp_edit)

        # 开发者 ID
        self.dev_id_edit = QLineEdit()
        self.dev_id_edit.setPlaceholderText("macOS 开发者证书 ID")
        form_layout.addRow('开发者 ID', self.dev_id_edit)

        # 权限授权文件
        self.entitlements_edit = QLineEdit()
        btn_ent = QPushButton('浏览')
        btn_ent.clicked.connect(
            lambda: self._choose_file(self.entitlements_edit, '选择权限文件', 'XML 文件 (*.xml *.plist)'))
        row_ent = QHBoxLayout()
        row_ent.addWidget(self.entitlements_edit, 1)
        row_ent.addWidget(btn_ent)
        form_layout.addRow('权限授权文件', row_ent)

        # 启用公证
        self.notarize_check = QCheckBox('启用公证认证')
        form_layout.addRow('', self.notarize_check)

        # 苹果账号
        self.apple_id_edit = QLineEdit()
        self.apple_id_edit.setPlaceholderText("Apple ID 邮箱")
        form_layout.addRow('苹果账号', self.apple_id_edit)

        # 苹果团队 ID
        self.apple_team_edit = QLineEdit()
        self.apple_team_edit.setPlaceholderText("10位团队ID")
        form_layout.addRow('苹果团队 ID', self.apple_team_edit)

        # 苹果应用专用密码
        self.apple_pass_edit = QLineEdit()
        self.apple_pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form_layout.addRow('苹果应用专用密码', self.apple_pass_edit)

        layout.addWidget(form_widget, 1)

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

    def _choose_file(self, line_edit: QLineEdit, title: str, filter: str = "所有文件 (*.*)"):
        """选择文件"""
        path, _ = QFileDialog.getOpenFileName(self, title, line_edit.text(), filter)
        if path:
            line_edit.setText(path)

    def _on_sign_enabled_changed(self, enabled: bool):
        """签名启用状态改变"""
        widgets = [
            self.persist_secret_check,
            self.sign_tool_edit, self.cert_path_edit, self.cert_pass_edit,
            self.timestamp_edit, self.dev_id_edit, self.entitlements_edit,
            self.notarize_check, self.apple_id_edit, self.apple_team_edit,
            self.apple_pass_edit
        ]

        for widget in widgets:
            widget.setEnabled(enabled)

    def _load_from_config(self):
        """从配置加载数据"""
        if not self.config:
            return

        signing = self.config.signing
        self.sign_enable_check.setChecked(signing.enabled)
        self.persist_secret_check.setChecked(self.config.persist_secrets)
        self.sign_tool_edit.setText(signing.sign_tool_path)
        self.cert_path_edit.setText(signing.certificate_path)
        self.cert_pass_edit.setText(signing.certificate_password)
        self.timestamp_edit.setText(signing.timestamp_server)
        self.dev_id_edit.setText(signing.developer_id)
        self.entitlements_edit.setText(signing.entitlements_path)
        self.notarize_check.setChecked(signing.notarization_enabled)
        self.apple_id_edit.setText(signing.apple_id)
        self.apple_team_edit.setText(signing.apple_team_id)
        self.apple_pass_edit.setText(signing.apple_app_password)

        # 更新控件启用状态
        self._on_sign_enabled_changed(signing.enabled)

    def _collect_changes(self) -> dict:
        """收集控件变化"""
        changes = {
            'persist_secrets': self.persist_secret_check.isChecked(),
            'signing': {
                'enabled': self.sign_enable_check.isChecked(),
                'sign_tool_path': self.sign_tool_edit.text().strip(),
                'certificate_path': self.cert_path_edit.text().strip(),
                'certificate_password': self.cert_pass_edit.text(),
                'timestamp_server': self.timestamp_edit.text().strip(),
                'developer_id': self.dev_id_edit.text().strip(),
                'entitlements_path': self.entitlements_edit.text().strip(),
                'notarization_enabled': self.notarize_check.isChecked(),
                'apple_id': self.apple_id_edit.text().strip(),
                'apple_team_id': self.apple_team_edit.text().strip(),
                'apple_app_password': self.apple_pass_edit.text(),
            }
        }

        return changes