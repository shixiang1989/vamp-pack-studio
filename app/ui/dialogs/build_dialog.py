from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QFormLayout, QLineEdit, QPushButton, QHBoxLayout,
    QPlainTextEdit, QComboBox, QCheckBox, QFileDialog, QGroupBox,
    QVBoxLayout, QDialogButtonBox, QLabel, QSpacerItem, QSizePolicy
)
from app.ui.dialogs.base_dialog import BaseConfigDialog
from app.utils.command_utils import split_custom_args
from app.models.build_config import DataMapping


class BuildOptionsDialog(BaseConfigDialog):
    def __init__(self, parent=None):
        super().__init__("构建选项", parent)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(10, 15, 10, 10)

        # ========== 第一行：程序图标 ==========
        icon_row = QHBoxLayout()
        icon_row.setSpacing(10)

        icon_label = QLabel('程序图标')
        icon_label.setStyleSheet("color: #ede7f6; font-weight: bold; font-size: 13px; min-width: 70px;")

        self.icon_edit = QLineEdit()
        self.icon_edit.setPlaceholderText('选择图标文件 (.ico / .png)')

        btn_icon = QPushButton('浏览')
        btn_icon.setFixedWidth(80)
        btn_icon.clicked.connect(self._choose_icon)

        icon_row.addWidget(icon_label)
        icon_row.addWidget(self.icon_edit, 1)
        icon_row.addWidget(btn_icon)

        layout.addLayout(icon_row)

        # ========== 第二行：隐式导入模块 + 排除模块（左右并排） ==========
        modules_row = QHBoxLayout()

        # 左侧：隐式导入模块
        implicit_group = QGroupBox('隐式导入模块')
        implicit_group.setStyleSheet("""
            QGroupBox {
                border: none;
                margin-top: 12px; /* 标题与上方间距，按需改 */
                background-color: transparent;  /* 去掉背景色 = 完全透明 */
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px; /* 标题靠左 */
                padding: 0 2px;
            }
        """)
        implicit_layout = QVBoxLayout(implicit_group)

        self.hidden_imports_edit = QPlainTextEdit()
        self.hidden_imports_edit.setMinimumHeight(100)
        self.hidden_imports_edit.setPlaceholderText("每行一个模块名\npandas\nnumpy\nPIL")
        implicit_layout.addWidget(self.hidden_imports_edit, 1)

        modules_row.addWidget(implicit_group, 1)

        # 右侧：排除模块
        exclude_group = QGroupBox('排除模块')
        exclude_group.setStyleSheet("""
            QGroupBox {
                border: none;
                margin-top: 12px; /* 标题与上方间距，按需改 */
                background-color: transparent;  /* 去掉背景色 = 完全透明 */
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px; /* 标题靠左 */
                padding: 0 2px;
            }
        """)
        exclude_layout = QVBoxLayout(exclude_group)

        self.exclude_modules_edit = QPlainTextEdit()
        self.exclude_modules_edit.setMinimumHeight(100)
        self.exclude_modules_edit.setPlaceholderText("排除不需要打包的模块\ntkinter\ntest")
        exclude_layout.addWidget(self.exclude_modules_edit, 1)

        modules_row.addWidget(exclude_group, 1)

        layout.addLayout(modules_row, 1)

        # ========== 第三行：资源文件 + 自定义参数（左右并排） ==========
        resources_row = QHBoxLayout()

        # 左侧：资源文件
        resource_group = QGroupBox('资源文件')
        resource_group.setStyleSheet("""
            QGroupBox {
                border: none;
                margin-top: 12px; /* 标题与上方间距，按需改 */
                background-color: transparent;  /* 去掉背景色 = 完全透明 */
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px; /* 标题靠左 */
                padding: 0 2px;
            }
        """)
        resource_layout = QVBoxLayout(resource_group)

        self.data_files_edit = QPlainTextEdit()
        self.data_files_edit.setMinimumHeight(80)
        self.data_files_edit.setPlaceholderText(
            "格式：源路径 => 目标路径\nimages/ => images/\nconfig.ini => .")
        resource_layout.addWidget(self.data_files_edit, 1)

        resources_row.addWidget(resource_group, 1)

        # 右侧：自定义参数
        custom_group = QGroupBox('自定义参数')
        custom_group.setStyleSheet("""
            QGroupBox {
                border: none;
                margin-top: 5px; /* 标题与上方间距，按需改 */
                background-color: transparent;  /* 去掉背景色 = 完全透明 */
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px; /* 标题靠左 */
                padding: 0 2px;
            }
        """)
        custom_layout = QVBoxLayout(custom_group)

        self.custom_args_edit = QPlainTextEdit()
        self.custom_args_edit.setMinimumHeight(80)
        self.custom_args_edit.setPlaceholderText(
            "每行一个自定义参数\n--hidden-import=requests\n--add-data=config.ini:.\n--disable-console")
        custom_layout.addWidget(self.custom_args_edit, 1)

        resources_row.addWidget(custom_group, 1)

        layout.addLayout(resources_row, 1)

        # ========== 第四行：Nuitka 编译器 + 插件 ==========
        nuitka_row = QHBoxLayout()
        nuitka_row.setSpacing(10)

        # 左侧：Nuitka 编译器 + LTO
        nuitka_left = QWidget()
        nuitka_left_layout = QVBoxLayout(nuitka_left)
        nuitka_left_layout.setContentsMargins(0, 0, 0, 0)
        nuitka_left_layout.setSpacing(8)

        compiler_row = QHBoxLayout()
        compiler_label = QLabel('Nuitka 编译器')
        compiler_label.setStyleSheet("color: #ede7f6; font-weight: bold; font-size: 13px; min-width: 100px;")

        self.compiler_combo = QComboBox()
        self.compiler_combo.addItems(['', 'msvc', 'gcc', 'clang'])
        self.compiler_combo.setMinimumWidth(150)

        compiler_row.addWidget(compiler_label)
        compiler_row.addWidget(self.compiler_combo, 1)
        nuitka_left_layout.addLayout(compiler_row)

        self.lto_check = QCheckBox('启用链接时优化 (LTO)')
        self.lto_check.setStyleSheet("color: #ede7f6;")
        nuitka_left_layout.addWidget(self.lto_check)

        nuitka_row.addWidget(nuitka_left, 1)

        # 右侧：插件
        plugin_group = QGroupBox('插件')
        plugin_group.setStyleSheet("""
            QGroupBox {
                border: none;
                background-color: transparent;  /* 去掉背景色 = 完全透明 */
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px; /* 标题靠左 */
            }
        """)
        plugin_layout = QVBoxLayout(plugin_group)
        plugin_layout.setSpacing(4)

        self.plugins_edit = QLineEdit()
        self.plugins_edit.setPlaceholderText("用逗号分隔插件名")
        plugin_layout.addWidget(self.plugins_edit, 1)

        nuitka_row.addWidget(plugin_group, 1)

        layout.addLayout(nuitka_row)

        # ========== 底部弹性空间 ==========
        layout.addStretch()

        # ========== 底部按钮 ==========
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Apply |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(self.apply_changes)

        # 按钮靠右排列
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(buttons)
        layout.addLayout(button_layout)

    def _choose_icon(self):
        """选择图标文件"""
        path, _ = QFileDialog.getOpenFileName(
            self,
            '选择程序图标',
            '',
            '图标格式支持(*.ico *.icns *.png)'
        )
        if path:
            self.icon_edit.setText(path)

    def _load_from_config(self):
        """从配置加载数据"""
        if not self.config:
            return

        self.icon_edit.setText(self.config.icon_path)
        self.hidden_imports_edit.setPlainText('\n'.join(self.config.hidden_imports))
        self.exclude_modules_edit.setPlainText('\n'.join(self.config.exclude_modules))
        self.data_files_edit.setPlainText(
            '\n'.join(f'{x.source} => {x.target}' for x in self.config.data_files)
        )
        self.compiler_combo.setCurrentText(self.config.compiler)
        self.lto_check.setChecked(self.config.lto)
        self.plugins_edit.setText(', '.join(self.config.plugins))
        self.custom_args_edit.setPlainText(' '.join(self.config.custom_args))

    def _collect_changes(self) -> dict:
        """收集控件变化"""
        changes = {}

        # 解析数据文件
        data_files = []
        for line in self.data_files_edit.toPlainText().splitlines():
            if '=>' in line:
                source, target = line.split('=>', 1)
                data_files.append(DataMapping(source.strip(), target.strip()))

        changes.update({
            'icon_path': self.icon_edit.text().strip(),
            'hidden_imports': [
                x.strip() for x in self.hidden_imports_edit.toPlainText().splitlines()
                if x.strip()
            ],
            'exclude_modules': [
                x.strip() for x in self.exclude_modules_edit.toPlainText().splitlines()
                if x.strip()
            ],
            'data_files': data_files,
            'compiler': self.compiler_combo.currentText().strip(),
            'lto': self.lto_check.isChecked(),
            'plugins': [
                x.strip() for x in self.plugins_edit.text().split(',')
                if x.strip()
            ],
            'custom_args': split_custom_args(self.custom_args_edit.toPlainText()),
        })

        return changes
