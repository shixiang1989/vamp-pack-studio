from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QThread
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.build_service import BuildService
from app.core.command_export_service import CommandExportService
from app.core.env_service import EnvService
from app.core.project_service import ProjectService
from app.core.validation_service import ValidationService
from app.db.repositories.build_profile_repo import BuildProfileRepository
from app.db.repositories.project_repo import ProjectRepository
from app.db.repositories.settings_repo import SettingsRepository
from app.db.repositories.template_repo import TemplateRepository
from app.db.sqlite_manager import SQLiteManager
from app.models.build_config import BuildConfig, DataMapping
from app.tasks.build_worker import BuildWorker
from app.ui.dialogs.build_dialog import BuildOptionsDialog
from app.ui.dialogs.environment_dialog import EnvironmentDialog
from app.ui.dialogs.help_dialog import HelpDialog
from app.ui.dialogs.settings_dialog import SettingsDialog
from app.ui.dialogs.signing_dialog import SigningConfigDialog
from app.ui.themes.vampire_theme import THEME
from app.ui.widgets.log_panel import LogPanel
from app.utils import auto_detect_resource_dirs
from app.utils.platform_utils import arch_label, current_platform


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('VampPack Studio V3 By RootK1tana')
        self.resize(1500, 940)
        self.setMinimumSize(1120, 720)

        app_dir = Path.home() / '.vamppack_studio'
        self.db = SQLiteManager(str(app_dir / 'data.sqlite3'))
        self.project_repo = ProjectRepository(self.db)
        self.profile_repo = BuildProfileRepository(self.db)
        self.template_repo = TemplateRepository(self.db)
        self.settings_repo = SettingsRepository(self.db)
        self.project_service = ProjectService()
        self.env_service = EnvService()
        self.validation = ValidationService(self.env_service)
        self.build_service = BuildService()
        self.command_export = CommandExportService()

        self.current_project_id = None
        self.current_profile_id = None
        self.worker_thread = None
        self.worker = None
        self.current_config = BuildConfig()
        self._dialogs = []

        self._init_ui_components()
        self._build_ui()
        self._load_templates()
        self._apply_saved_settings()
        self._set_defaults()
        self._refresh_environment_status()

    def _init_ui_components(self):
        self.template_combo = QComboBox()
        self.engine_combo = QComboBox()
        self.target_combo = QComboBox()
        self.arch_combo = QComboBox()
        self.python_combo = QComboBox()
        self.entry_file_combo = QComboBox()
        self.project_root_edit = QLineEdit()
        self.profile_name_edit = QLineEdit()
        self.output_dir_edit = QLineEdit()
        self.app_name_edit = QLineEdit()

        self.console_check = QCheckBox('控制台模式')
        self.onefile_check = QCheckBox('单文件打包输出')
        self.standalone_check = QCheckBox('Nuitka 独立打包')
        self.clean_check = QCheckBox('纯净打包')
        self.auto_install_check = QCheckBox('自动安装依赖库')
        self.lto_check = QCheckBox('LTO优化')

        self.profile_list = QListWidget()
        self.result_log = LogPanel()
        self.result_command = QPlainTextEdit()
        self.result_status = QLabel('尚未执行打包')
        self.result_artifact = QLabel('-')
        self.result_size = QLabel('-')
        self.result_time = QLabel('-')
        self.progress_label = QLabel('空闲')
        self.progress = QProgressBar()
        self.platform_hint = QLabel('')
        self.engine_help = QLabel('PyInstaller：操作简易。Nuitka：功能高阶，需依赖编译器环境。')

        self.precheck_btn = QPushButton('前置检测')
        self.save_btn = QPushButton('保存')
        self.delete_btn = QPushButton('删除')
        self.export_btn = QPushButton('导出打包命令')
        self.build_btn = QPushButton('开始打包')
        self.cancel_btn = QPushButton('取消')

    def _build_ui(self):
        root = QWidget()
        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        top_row = QWidget()
        top_layout = QHBoxLayout(top_row)
        top_layout.setSpacing(10)
        top_layout.addWidget(self._build_project_group(), 2)
        top_layout.addWidget(self._build_engine_group(), 2)
        top_layout.addWidget(self._build_actions_group(), 1)

        bottom_row = QWidget()
        bottom_layout = QHBoxLayout(bottom_row)
        bottom_layout.setSpacing(10)
        bottom_layout.addWidget(self._build_profiles_group(), 1)

        results_group = QGroupBox('打包结果')
        results_layout = QVBoxLayout(results_group)
        results_layout.addWidget(self._build_results_tab(), 1)
        bottom_layout.addWidget(results_group, 3)

        main_layout.addWidget(top_row, 1)
        main_layout.addWidget(bottom_row, 3)
        self.setCentralWidget(root)
        self._build_menubar()

    def _build_menubar(self):
        menubar = self.menuBar()
        file_menu = menubar.addMenu('文件')

        act_save = QAction('保存配置', self)
        act_save.triggered.connect(self._save_profile)
        file_menu.addAction(act_save)

        act_export = QAction('导出命令', self)
        act_export.triggered.connect(self._export_command)
        file_menu.addAction(act_export)

        file_menu.addSeparator()

        act_exit = QAction('退出', self)
        act_exit.triggered.connect(self.close)
        file_menu.addAction(act_exit)

        build_action = QAction('构建选项', self)
        build_action.triggered.connect(self._show_build_dialog)
        menubar.addAction(build_action)

        signing_action = QAction('签名设置', self)
        signing_action.triggered.connect(self._show_signing_dialog)
        menubar.addAction(signing_action)

        env_action = QAction('环境检查', self)
        env_action.triggered.connect(self._show_environment_dialog)
        menubar.addAction(env_action)

        settings_action = QAction('应用设置', self)
        settings_action.triggered.connect(self._show_settings_dialog)
        menubar.addAction(settings_action)

        help_action = QAction('使用帮助', self)
        help_action.triggered.connect(self._show_help_dialog)
        menubar.addAction(help_action)

        self.statusBar().show()

    def _build_project_group(self):
        box = QGroupBox('项目')
        layout = QFormLayout(box)
        layout.setSpacing(14)
        layout.setContentsMargins(10, 25, 10, 15)

        btn_root = QPushButton('浏览')
        btn_root.clicked.connect(self._choose_project_root)
        row1 = QHBoxLayout()
        row1.addWidget(self.project_root_edit, 1)
        row1.addWidget(btn_root)
        layout.addRow(QLabel('项目根目录'), row1)

        self.profile_name_edit.setText('默认')
        layout.addRow(QLabel('配置方案名称'), self.profile_name_edit)

        self.entry_file_combo.setEditable(True)
        btn_entry = QPushButton('选择')
        btn_entry.clicked.connect(self._choose_entry_file)
        row2 = QHBoxLayout()
        row2.addWidget(self.entry_file_combo, 1)
        row2.addWidget(btn_entry)
        layout.addRow(QLabel('入口文件'), row2)

        self.python_combo.setEditable(True)
        btn_py = QPushButton('自动检测')
        btn_py.clicked.connect(self._refresh_interpreters)
        row3 = QHBoxLayout()
        row3.addWidget(self.python_combo, 1)
        row3.addWidget(btn_py)
        layout.addRow('Python 解释器', row3)

        btn_out = QPushButton('浏览')
        btn_out.clicked.connect(self._choose_output_dir)
        row4 = QHBoxLayout()
        row4.addWidget(self.output_dir_edit, 1)
        row4.addWidget(btn_out)
        layout.addRow('输出目录', row4)
        layout.addRow('应用名称', self.app_name_edit)
        layout.addRow('', QWidget())
        return box

    def _build_engine_group(self):
        box = QGroupBox('打包模式')
        layout = QFormLayout(box)
        layout.setSpacing(14)
        layout.setContentsMargins(10, 25, 10, 15)

        self.engine_combo.addItems(['pyinstaller', 'nuitka'])
        self.engine_combo.currentTextChanged.connect(self._refresh_environment_status)
        self.engine_combo.currentTextChanged.connect(self._sync_engine_logic)
        layout.addRow('打包引擎', self.engine_combo)

        self.target_combo.addItems(['windows', 'macos', 'linux'])
        self.target_combo.currentTextChanged.connect(self._sync_platform_hint)
        layout.addRow('目标操作系统', self.target_combo)

        self.arch_combo.addItems(['default', 'x86_64', 'arm64', 'universal'])
        layout.addRow('系统架构', self.arch_combo)

        self.template_combo.currentIndexChanged.connect(self._apply_template)
        layout.addRow('模板', self.template_combo)

        options_widget = QWidget()
        options_grid = QGridLayout(options_widget)
        options_grid.setSpacing(4)
        options_grid.setContentsMargins(0, 0, 0, 0)

        checkbox_style = """
            QCheckBox { spacing: 6px; padding: 3px 5px; border-radius: 4px; }
            QCheckBox:hover { background-color: #2a2a2a; }
            QCheckBox::indicator {
                width: 16px; height: 16px; border-radius: 3px;
                border: 1px solid #555; background-color: #1e1e1e;
            }
            QCheckBox::indicator:checked { background-color: #0078d4; border-color: #0078d4; }
            QCheckBox::indicator:hover { border-color: #888; }
        """

        for widget, text, row, col in [
            (self.console_check, '🖥️ 控制台模式', 0, 0),
            (self.onefile_check, '📦 单文件打包', 0, 1),
            (self.standalone_check, '🔧 Nuitka 独立打包', 1, 0),
            (self.clean_check, '🧹 纯净打包', 1, 1),
            (self.auto_install_check, '📥 自动安装依赖', 2, 0),
            (self.lto_check, '⚡ LTO 优化', 2, 1),
        ]:
            widget.setText(text)
            widget.setChecked(False)
            widget.setStyleSheet(checkbox_style)
            options_grid.addWidget(widget, row, col)

        layout.addRow('选项', options_widget)
        return box

    def _build_actions_group(self):
        box = QGroupBox('操作')
        layout = QVBoxLayout(box)
        layout.setSpacing(14)
        layout.setContentsMargins(10, 25, 10, 15)
        layout.addWidget(self.platform_hint)
        self.progress.setValue(0)
        layout.addWidget(self.progress_label)
        layout.addWidget(self.progress)

        buttons_widget = QWidget()
        buttons_layout = QVBoxLayout(buttons_widget)
        buttons_layout.setSpacing(6)

        r1 = QHBoxLayout()
        self.precheck_btn.clicked.connect(self._precheck)
        self.save_btn.clicked.connect(self._save_profile)
        self.delete_btn.clicked.connect(self._delete_profile)
        r1.addWidget(self.precheck_btn)
        r1.addWidget(self.save_btn)
        r1.addWidget(self.delete_btn)
        buttons_layout.addLayout(r1)

        r2 = QHBoxLayout()
        self.export_btn.clicked.connect(self._export_command)
        self.build_btn.clicked.connect(self._start_build)
        self.cancel_btn.clicked.connect(self._cancel_build)
        self.cancel_btn.setEnabled(False)
        r2.addWidget(self.export_btn)
        r2.addWidget(self.build_btn)
        r2.addWidget(self.cancel_btn)
        buttons_layout.addLayout(r2)

        layout.addWidget(buttons_widget)
        layout.addStretch()
        return box

    def _build_profiles_group(self):
        box = QGroupBox('配置方案')
        layout = QVBoxLayout(box)
        layout.setSpacing(14)
        layout.setContentsMargins(10, 25, 10, 15)

        btn_row = QHBoxLayout()
        add_btn = QPushButton('＋ 新建')
        add_btn.clicked.connect(self._create_new_profile)
        btn_row.addWidget(add_btn, 1)

        refresh_btn = QPushButton('↻ 刷新')
        refresh_btn.clicked.connect(self._refresh_profile_list)
        btn_row.addWidget(refresh_btn, 1)
        layout.addLayout(btn_row)

        self.profile_list.setMinimumHeight(120)
        self.profile_list.itemDoubleClicked.connect(self._load_profile_from_list)
        layout.addWidget(self.profile_list, 1)
        return box

    def _create_new_profile(self):
        self.profile_name_edit.setText('新配置方案')
        self.current_profile_id = None
        self.result_status.setText('尚未执行打包')
        self.result_artifact.setText('-')
        self.result_size.setText('-')
        self.result_time.setText('-')
        self.result_command.clear()
        self.result_log.clear()
        self.result_log.info('已创建新的配置方案')

    def _build_results_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        status_widget = QWidget()
        status_layout = QHBoxLayout(status_widget)
        status_layout.setContentsMargins(0, 0, 0, 0)
        for label_text, value_widget in [
            ('状态:', self.result_status),
            ('输出文件:', self.result_artifact),
            ('大小:', self.result_size),
            ('耗时:', self.result_time),
        ]:
            label = QLabel(label_text)
            label.setStyleSheet('font-weight: bold; color: #e0e0e0;')
            status_layout.addWidget(label)
            status_layout.addWidget(value_widget)
            if value_widget is not self.result_time:
                status_layout.addStretch()
        layout.addWidget(status_widget)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setObjectName('horizontalSeparator')
        layout.addWidget(separator)

        result_content = QWidget()
        result_content_layout = QHBoxLayout(result_content)
        result_content_layout.setContentsMargins(0, 0, 0, 0)
        result_content_layout.setSpacing(8)

        command_widget = QWidget()
        command_layout = QVBoxLayout(command_widget)
        command_layout.setContentsMargins(0, 0, 0, 0)
        command_title = QLabel('📋 打包命令')
        command_title.setStyleSheet('font-weight: bold; font-size: 12px; color: #6a9955; padding-bottom: 4px;')
        command_layout.addWidget(command_title)
        self.result_command.setReadOnly(True)
        self.result_command.setMinimumHeight(120)
        command_layout.addWidget(self.result_command, 1)
        result_content_layout.addWidget(command_widget, 1)

        log_widget = QWidget()
        log_layout = QVBoxLayout(log_widget)
        log_layout.setContentsMargins(0, 0, 0, 0)
        log_title = QLabel('📝 执行日志')
        log_title.setStyleSheet('font-weight: bold; font-size: 12px; color: #569cd6; padding-bottom: 4px;')
        log_layout.addWidget(log_title)
        self.result_log.setMinimumHeight(120)
        log_layout.addWidget(self.result_log, 1)
        result_content_layout.addWidget(log_widget, 1)
        layout.addWidget(result_content, 1)
        return w

    def _set_defaults(self):
        self.engine_combo.setCurrentText('pyinstaller')
        self.standalone_check.setEnabled(True)
        self.lto_check.setEnabled(True)
        if self.engine_combo.currentText() == 'pyinstaller':
            self.standalone_check.setEnabled(False)
            self.lto_check.setEnabled(False)
        self.target_combo.setCurrentText(current_platform())
        self.arch_combo.setCurrentText(arch_label() if arch_label() in ['x86_64', 'arm64'] else 'default')
        self._sync_platform_hint()
        self._sync_engine_logic()

    def _apply_saved_settings(self):
        self.default_output_dir = self.settings_repo.get('default_output_dir', '')
        self.default_engine = self.settings_repo.get('default_engine', 'pyinstaller')
        self.default_target = self.settings_repo.get('default_target', current_platform())
        self.default_auto_install = self.settings_repo.get('default_auto_install', '1') == '1'
        self.engine_combo.setCurrentText(self.default_engine)
        self.target_combo.setCurrentText(self.default_target)
        self.auto_install_check.setChecked(self.default_auto_install)

    def _load_templates(self):
        self.template_combo.clear()
        self.template_combo.addItem('None', None)
        for tpl in self.template_repo.list_all():
            self.template_combo.addItem(tpl['name'], tpl['id'])

    def _apply_template(self):
        template_id = self.template_combo.currentData()
        if not template_id:
            return
        cfg = self.template_repo.load_config(int(template_id))
        if not cfg:
            return
        self.console_check.setChecked(cfg.console)
        self.onefile_check.setChecked(cfg.onefile)
        self.clean_check.setChecked(cfg.clean)
        self.standalone_check.setChecked(cfg.standalone)
        if hasattr(self, 'lto_check'):
            self.lto_check.setChecked(cfg.lto)
        self._sync_engine_logic()

    def _sync_platform_hint(self):
        self.platform_hint.setText(
            f'当前系统: {current_platform()}\n目标平台: {self.target_combo.currentText()}\n二者不一致时，禁止执行打包'
        )

    def _choose_project_root(self):
        path = QFileDialog.getExistingDirectory(self, '选择项目根目录')
        if not path:
            return
        self.project_root_edit.setText(path)
        self.output_dir_edit.setText(self.default_output_dir or os.path.join(path, 'dist'))
        info = self.project_service.inspect(path)
        self.app_name_edit.setText(info['name'])
        self.entry_file_combo.clear()
        self.entry_file_combo.addItems(info['entry_candidates'])
        if info['entry_candidates']:
            self.entry_file_combo.setCurrentText(info['entry_candidates'][0])
        resources = auto_detect_resource_dirs(path)
        if resources:
            self.result_log.info('自动检测到资源文件夹:\n' + ', \n'.join(r.target for r in resources))
            self.current_config.data_files = resources
        self._refresh_interpreters()
        self._ensure_project_saved_for_listing()

    def _choose_entry_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            '选择入口文件',
            self.project_root_edit.text() or os.getcwd(),
            'Python Files (*.py)',
        )
        if path:
            if self.entry_file_combo.findText(path) == -1:
                self.entry_file_combo.addItem(path)
            self.entry_file_combo.setCurrentText(path)

    def _choose_output_dir(self):
        path = QFileDialog.getExistingDirectory(
            self,
            '选择输出目录',
            self.output_dir_edit.text() or self.project_root_edit.text() or os.getcwd(),
        )
        if path:
            self.output_dir_edit.setText(path)

    def _refresh_interpreters(self):
        self.python_combo.clear()
        items = self.env_service.detect_interpreters(self.project_root_edit.text())
        for item in items:
            label = f"{item['version']} | {item['type']} | {item['path']}"
            self.python_combo.addItem(('★ ' if item['recommended'] else '') + label, item['path'])
        if items:
            self.python_combo.setCurrentIndex(0)
        self._refresh_environment_status()

    def _collect_config(self):
        cfg = BuildConfig()
        cfg.profile_name = self.profile_name_edit.text().strip() or 'Default'
        cfg.project_root = self.project_root_edit.text().strip()
        cfg.project_name = os.path.basename(cfg.project_root.rstrip('/\\')) if cfg.project_root else ''
        cfg.entry_file = self.entry_file_combo.currentText().strip()
        cfg.python_path = self.python_combo.currentData() or self.python_combo.currentText().split('|')[-1].strip()
        cfg.engine = self.engine_combo.currentText().strip()
        cfg.target_platform = self.target_combo.currentText().strip()
        cfg.target_arch = self.arch_combo.currentText().strip()
        cfg.output_dir = self.output_dir_edit.text().strip()
        cfg.app_name = self.app_name_edit.text().strip() or cfg.project_name
        cfg.console = self.console_check.isChecked()
        cfg.onefile = self.onefile_check.isChecked()
        cfg.standalone = self.standalone_check.isChecked()
        cfg.clean = self.clean_check.isChecked()
        cfg.auto_install_deps = self.auto_install_check.isChecked()

        cfg.icon_path = self.current_config.icon_path
        cfg.compiler = self.current_config.compiler
        cfg.lto = self.lto_check.isChecked()
        cfg.plugins = self.current_config.plugins
        cfg.hidden_imports = self.current_config.hidden_imports
        cfg.exclude_modules = self.current_config.exclude_modules
        cfg.data_files = self.current_config.data_files
        cfg.binary_files = self.current_config.binary_files
        cfg.custom_args = self.current_config.custom_args
        cfg.persist_secrets = self.current_config.persist_secrets
        cfg.signing = self.current_config.signing
        return cfg

    def _fill_form(self, cfg: BuildConfig):
        self.profile_name_edit.setText(cfg.profile_name)
        self.project_root_edit.setText(cfg.project_root)
        if self.entry_file_combo.findText(cfg.entry_file) == -1:
            self.entry_file_combo.addItem(cfg.entry_file)
        self.entry_file_combo.setCurrentText(cfg.entry_file)
        self._refresh_interpreters()
        idx = self.python_combo.findData(cfg.python_path)
        if idx >= 0:
            self.python_combo.setCurrentIndex(idx)
        self.engine_combo.setCurrentText(cfg.engine)
        self.target_combo.setCurrentText(cfg.target_platform)
        self.arch_combo.setCurrentText(cfg.target_arch)
        self.output_dir_edit.setText(cfg.output_dir)
        self.app_name_edit.setText(cfg.app_name)
        self.console_check.setChecked(cfg.console)
        self.onefile_check.setChecked(cfg.onefile)
        self.standalone_check.setChecked(cfg.standalone)
        self.clean_check.setChecked(cfg.clean)
        self.auto_install_check.setChecked(cfg.auto_install_deps)
        self.lto_check.setChecked(cfg.lto)
        self.current_config = cfg
        self._refresh_environment_status()

    def _ensure_project_saved_for_listing(self):
        root = self.project_root_edit.text().strip()
        if not root:
            return
        project_name = self.app_name_edit.text().strip() or os.path.basename(root)
        self.current_project_id = self.project_repo.upsert(project_name, root)
        self._refresh_profile_list()

    def _refresh_profile_list(self):
        self.profile_list.clear()
        if not self.current_project_id:
            return
        for item in self.profile_repo.list_by_project(self.current_project_id):
            self.profile_list.addItem(f"{item['id']} | {item['profile_name']} | {item['engine']} | {item['target_platform']}")

    def _load_profile_from_list(self, item):
        profile_id = int(item.text().split('|', 1)[0].strip())
        cfg = self.profile_repo.load_config(profile_id)
        if cfg:
            self.current_profile_id = profile_id
            self._fill_form(cfg)
            self.result_log.info(f'已加载配置方案 {cfg.profile_name}')

    def _save_profile(self):
        cfg = self._collect_config()
        if not cfg.project_root:
            QMessageBox.warning(self, '无法保存', '请先选择项目根目录。')
            return
        self._ensure_project_saved_for_listing()
        self.current_profile_id = self.profile_repo.save(self.current_project_id, cfg, self.current_profile_id)
        self._refresh_profile_list()
        self.result_log.success(f'配置方案已保存 {cfg.profile_name}')

    def _delete_profile(self):
        if not self.current_profile_id:
            QMessageBox.information(self, '删除配置方案', '暂无已加载的配置方案可删除。')
            return
        self.profile_repo.delete(self.current_profile_id)
        self.current_profile_id = None
        self._refresh_profile_list()
        self.result_log.info('配置方案已删除！')

    def _precheck(self):
        cfg = self._collect_config()
        errors = self.validation.validate(cfg)
        report = ['前置检测通过' if not errors else '前置检测失败:\n- ' + '\n- '.join(errors)]
        for name, state, detail in self.env_service.environment_report(cfg.python_path, cfg.target_platform, cfg.compiler):
            report.append(f'{name}: {state} - {detail}')
        self.result_log.setPlainText('\n'.join(report))

    def _export_command(self):
        cfg = self._collect_config()
        try:
            command = self.command_export.export(cfg)
            self.result_command.setPlainText(command)
            self.result_log.append_line('[命令已导出] ' + command)
        except Exception as exc:
            QMessageBox.warning(self, '导出失败', str(exc))

    def _refresh_environment_status(self):
        python_path = self.python_combo.currentData() or (
            self.python_combo.currentText().split('|')[-1].strip() if self.python_combo.currentText() else ''
        )
        self.env_service.environment_report(
            python_path,
            self.target_combo.currentText(),
            self.current_config.compiler if hasattr(self, 'current_config') else '',
        )
        for dialog in self._dialogs:
            if isinstance(dialog, EnvironmentDialog):
                dialog._refresh_environment()

    def _show_build_dialog(self):
        dialog = BuildOptionsDialog(self)
        dialog.load_config(self.current_config)
        dialog.configUpdated.connect(self._on_config_updated)
        dialog.show()
        self._dialogs.append(dialog)
        dialog.finished.connect(lambda: self._dialogs.remove(dialog) if dialog in self._dialogs else None)

    def _show_signing_dialog(self):
        dialog = SigningConfigDialog(self)
        dialog.load_config(self.current_config)
        dialog.configUpdated.connect(self._on_config_updated)
        dialog.show()
        self._dialogs.append(dialog)
        dialog.finished.connect(lambda: self._dialogs.remove(dialog) if dialog in self._dialogs else None)

    def _show_environment_dialog(self):
        dialog = EnvironmentDialog(self)
        dialog.set_env_service(self.env_service)
        dialog.load_config(self.current_config)
        dialog.show()
        self._dialogs.append(dialog)
        dialog.finished.connect(lambda: self._dialogs.remove(dialog) if dialog in self._dialogs else None)

    def _show_settings_dialog(self):
        dialog = SettingsDialog(self)
        dialog.load_settings(self.settings_repo)

        def on_settings_applied():
            self._save_settings_from_dialog(dialog.get_settings())

        def on_settings_accepted():
            self._save_settings_from_dialog(dialog.get_settings())
            dialog.accept()

        button_box = dialog.findChild(QDialogButtonBox)
        button_box.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(on_settings_applied)
        button_box.button(QDialogButtonBox.StandardButton.Ok).clicked.connect(on_settings_accepted)

        dialog.show()
        self._dialogs.append(dialog)
        dialog.finished.connect(lambda: self._dialogs.remove(dialog) if dialog in self._dialogs else None)

    def _show_help_dialog(self):
        dialog = HelpDialog(self)
        dialog.show()
        self._dialogs.append(dialog)
        dialog.finished.connect(lambda: self._dialogs.remove(dialog) if dialog in self._dialogs else None)

    def _on_config_updated(self, changes: dict):
        for key, value in changes.items():
            if key == 'signing':
                for sign_key, sign_value in value.items():
                    setattr(self.current_config.signing, sign_key, sign_value)
            else:
                setattr(self.current_config, key, value)
        self._refresh_environment_status()
        self.result_log.info(f'配置已更新: {", ".join(changes.keys())}')

    def _save_settings_from_dialog(self, settings: dict):
        for key, value in settings.items():
            self.settings_repo.set(key, value)
        self.default_output_dir = settings.get('default_output_dir', '')
        self.default_engine = settings.get('default_engine', 'pyinstaller')
        self.default_target = settings.get('default_target', current_platform())
        self.default_auto_install = settings.get('default_auto_install', '1') == '1'
        self.result_log.success('应用设置已保存')

    def _start_build(self):
        cfg = self._collect_config()
        errors = self.validation.validate(cfg, allow_cross_platform_save=False)
        if errors:
            self._show_build_failure(errors, '')
            return
        if cfg.engine.lower() == 'nuitka' and not self._check_nuitka_environment_before_build(cfg):
            return

        self.result_log.clear()
        self.result_status.setText('正在运行')
        self.result_artifact.setText('-')
        self.result_size.setText('-')
        self.result_time.setText('-')
        self.result_command.clear()

        self.worker_thread = QThread(self)
        self.worker = BuildWorker(cfg)
        self.worker.moveToThread(self.worker_thread)
        self.worker_thread.started.connect(self.worker.run)
        self.worker.log.connect(self.result_log.append_line)
        self.worker.stage.connect(self._on_stage)
        self.worker.finished.connect(self._on_finished)
        self.worker.finished.connect(self.worker_thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker_thread.finished.connect(self.worker_thread.deleteLater)
        self.build_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.worker_thread.start()

    def _cancel_build(self):
        if self.worker:
            self.worker.cancel()
            self.result_log.append_line('已请求取消任务...')

    def _on_stage(self, text: str, value: int):
        self.progress_label.setText(text)
        if 20 <= value <= 90:
            self.progress.setRange(0, 0)
            self.update_progress_bar_pixel(value)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(value)

    def update_progress_bar_pixel(self, value):
        green_value = int(value * 2.55)
        self.progress.setStyleSheet(
            f"""
            QProgressBar::chunk {{
                background-color: rgba(0, {green_value}, 0, 0.8);
                width: 10px;
                border-radius: 1px;
                margin: 0px 1px;
            }}
            """
        )

    def _on_finished(self, success: bool, data: dict):
        self.build_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress.setRange(0, 100)

        if success:
            artifact = data.get('artifact_path', '')
            artifact_size = int(data.get('artifact_size', 0) or 0)
            self.result_status.setText('成功')
            self.result_artifact.setText(artifact or '-')
            self.result_size.setText(self._format_bytes(artifact_size) if artifact_size else '-')
            self.result_time.setText(f"{data.get('seconds', 0)} s")
            self.result_command.setPlainText(data.get('command', ''))
            self.result_log.success('打包完成')
            if not artifact:
                self.result_log.error('未能定位明确的输出产物，请检查 dist 目录。')
        else:
            self._show_build_failure(data.get('errors', ['Unknown failure']), data.get('log', ''))

    def _show_build_failure(self, errors, log):
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        msg = '\n'.join(errors)
        self.result_status.setText('失败')
        self.result_artifact.setText('-')
        self.result_size.setText('-')
        self.result_time.setText('-')
        self.result_log.setPlainText(log or msg)
        self.result_log.error(msg)
        QMessageBox.warning(self, '打包失败', msg)

    def _sync_engine_logic(self):
        engine = self.engine_combo.currentText().lower()
        is_nuitka = engine == 'nuitka'
        self.standalone_check.setEnabled(is_nuitka)
        if not is_nuitka:
            self.standalone_check.setChecked(False)
        self.lto_check.setEnabled(is_nuitka)
        if not is_nuitka:
            self.lto_check.setChecked(False)
        if is_nuitka:
            self._check_nuitka_environment_on_switch()

    def _check_nuitka_environment_on_switch(self):
        if not getattr(self, 'env_service', None):
            return
        cfg = self._collect_config()
        if not cfg:
            return
        ok, message = self.env_service.validate_nuitka_compiler_environment(
            cfg.python_path,
            cfg.target_platform,
            getattr(cfg, 'compiler', None),
        )
        if not ok:
            QMessageBox.warning(self, 'Nuitka 环境检查', message)

    def _check_nuitka_environment_before_build(self, cfg) -> bool:
        if not getattr(self, 'env_service', None):
            QMessageBox.warning(self, '运行环境检查', '环境服务未初始化，无法检查 Nuitka 编译器环境。')
            return False
        ok, message = self.env_service.validate_nuitka_compiler_environment(
            cfg.python_path,
            cfg.target_platform,
            getattr(cfg, 'compiler', None),
        )
        if not ok:
            QMessageBox.warning(self, '运行环境检查', message)
            return False
        return True

    @staticmethod
    def _format_bytes(num_bytes: int) -> str:
        units = ['B', 'KB', 'MB', 'GB']
        value = float(num_bytes)
        for unit in units:
            if value < 1024 or unit == units[-1]:
                return f'{round(value, 2)} {unit}'
            value /= 1024
        return f'{num_bytes} B'


def resource_path(relative_path: str) -> Path:
    if getattr(sys, 'frozen', False):
        base_path = Path(getattr(sys, '_MEIPASS'))
    else:
        base_path = Path(__file__).resolve().parent
    return base_path / relative_path


def run():
    app = QApplication([])
    icon_path = resource_path('app/resource/images/ico.ico')
    win_icon = QIcon(str(icon_path))
    if win_icon.isNull():
        print(f'[ERROR] icon load failed: {icon_path}')
    else:
        print(f'[OK] icon loaded: {icon_path}')
    app.setWindowIcon(win_icon)
    app.setStyleSheet(THEME)
    window = MainWindow()
    window.setWindowIcon(win_icon)
    window.show()
    app.exec()
