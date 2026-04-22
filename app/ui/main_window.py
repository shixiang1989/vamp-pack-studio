from __future__ import annotations
import os
from pathlib import Path
from PySide6.QtCore import QThread, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow,
    QMessageBox, QPushButton, QPlainTextEdit, QProgressBar, QScrollArea,
    QSizePolicy, QSplitter, QTabWidget, QTextEdit, QVBoxLayout, QWidget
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
from app.models.build_config import BuildConfig, DataMapping, SigningConfig
from app.tasks.build_worker import BuildWorker
from app.ui.themes.vampire_theme import THEME
from app.ui.widgets.log_panel import LogPanel
from app.utils.command_utils import split_custom_args
from app.utils.platform_utils import arch_label, current_platform

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('VampPack Studio V3')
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
        self._build_ui()
        self._load_templates()
        self._apply_saved_settings()
        self._set_defaults()
        self._refresh_environment_status()

    def _build_ui(self):
        root = QWidget()
        main_layout = QVBoxLayout(root)
        title = QLabel('VampPack Studio'); title.setObjectName('titleLabel')
        subtitle = QLabel('适配 PyInstaller 与 Nuitka 的高效 Python 程序打包平台'); subtitle.setObjectName('subtitleLabel')
        main_layout.addWidget(title); main_layout.addWidget(subtitle)
        splitter = QSplitter(Qt.Horizontal); splitter.setChildrenCollapsible(False)

        left = QWidget(); left_layout = QVBoxLayout(left)
        left_layout.addWidget(self._build_project_group())
        left_layout.addWidget(self._build_engine_group())
        left_layout.addWidget(self._build_actions_group())
        left_layout.addWidget(self._build_profiles_group())
        left_layout.addStretch(1)
        left_scroll = QScrollArea(); left_scroll.setWidgetResizable(True); left_scroll.setFrameShape(QFrame.NoFrame); left_scroll.setWidget(left)

        right = QWidget(); right_layout = QVBoxLayout(right)
        self.tabs = QTabWidget(); self.tabs.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.tabs.addTab(self._build_build_tab(), '构建打包')
        self.tabs.addTab(self._build_signing_tab(), '程序签名')
        self.tabs.addTab(self._build_environment_tab(), '运行环境')
        self.tabs.addTab(self._build_results_tab(), '打包结果')
        self.tabs.addTab(self._build_settings_tab(), '设置')
        self.tabs.addTab(self._build_help_tab(), '帮助')
        right_layout.addWidget(self.tabs, 1)

        splitter.addWidget(left_scroll); splitter.addWidget(right)
        splitter.setStretchFactor(0, 0); splitter.setStretchFactor(1, 1); splitter.setSizes([420, 1080])
        main_layout.addWidget(splitter, 1)
        self.setCentralWidget(root)
        file_menu = self.menuBar().addMenu('文件')
        act = QAction('保存配置方案', self); act.triggered.connect(self._save_profile); file_menu.addAction(act)
        act2 = QAction('导出打包指令', self); act2.triggered.connect(self._export_command); file_menu.addAction(act2)

    def _build_project_group(self):
        box = QGroupBox('项目'); layout = QFormLayout(box)
        self.project_root_edit = QLineEdit(); btn_root = QPushButton('浏览'); btn_root.clicked.connect(self._choose_project_root)
        row1 = QHBoxLayout(); row1.addWidget(self.project_root_edit, 1); row1.addWidget(btn_root); layout.addRow('项目根目录', row1)
        self.profile_name_edit = QLineEdit('默认'); layout.addRow('配置方案名称', self.profile_name_edit)
        self.entry_file_combo = QComboBox(); self.entry_file_combo.setEditable(True); btn_entry = QPushButton('选择'); btn_entry.clicked.connect(self._choose_entry_file)
        row2 = QHBoxLayout(); row2.addWidget(self.entry_file_combo, 1); row2.addWidget(btn_entry); layout.addRow('入口文件', row2)
        self.python_combo = QComboBox(); self.python_combo.setEditable(True); btn_py = QPushButton('自动检测'); btn_py.clicked.connect(self._refresh_interpreters)
        row3 = QHBoxLayout(); row3.addWidget(self.python_combo, 1); row3.addWidget(btn_py); layout.addRow('Python 解释器', row3)
        self.output_dir_edit = QLineEdit(); btn_out = QPushButton('浏览'); btn_out.clicked.connect(self._choose_output_dir)
        row4 = QHBoxLayout(); row4.addWidget(self.output_dir_edit, 1); row4.addWidget(btn_out); layout.addRow('输出目录', row4)
        self.app_name_edit = QLineEdit(); layout.addRow('应用名称', self.app_name_edit)
        return box

    def _build_engine_group(self):
        box = QGroupBox('打包模式'); layout = QFormLayout(box)
        self.engine_combo = QComboBox(); self.engine_combo.addItems(['pyinstaller', 'nuitka']); self.engine_combo.currentTextChanged.connect(self._refresh_environment_status)
        self.target_combo = QComboBox(); self.target_combo.addItems(['windows', 'macos', 'linux']); self.target_combo.currentTextChanged.connect(self._sync_platform_hint)
        self.arch_combo = QComboBox(); self.arch_combo.addItems(['default', 'x86_64', 'arm64', 'universal'])
        self.template_combo = QComboBox(); self.template_combo.currentIndexChanged.connect(self._apply_template)
        self.engine_help = QLabel('PyInstaller：操作简易。Nuitka：功能高阶，需依赖编译器环境。'); self.engine_help.setWordWrap(True)
        self.console_check = QCheckBox('控制台模式'); self.console_check.setChecked(True)
        self.onefile_check = QCheckBox('单文件打包输出'); self.onefile_check.setChecked(True)
        self.standalone_check = QCheckBox('Nuitka 独立打包'); self.standalone_check.setChecked(True)
        self.clean_check = QCheckBox('纯净打包'); self.clean_check.setChecked(True)
        self.auto_install_check = QCheckBox('自动安装依赖库'); self.auto_install_check.setChecked(True)
        layout.addRow('打包引擎', self.engine_combo); layout.addRow('目标操作系统', self.target_combo); layout.addRow('系统架构', self.arch_combo)
        layout.addRow('模板', self.template_combo); layout.addRow('', self.engine_help); layout.addRow('', self.console_check)
        layout.addRow('', self.onefile_check); layout.addRow('', self.standalone_check); layout.addRow('', self.clean_check); layout.addRow('', self.auto_install_check)
        return box

    def _build_actions_group(self):
        box = QGroupBox('操作'); layout = QVBoxLayout(box)
        self.platform_hint = QLabel(''); self.progress_label = QLabel('空闲'); self.progress = QProgressBar(); self.progress.setValue(0)
        r1 = QHBoxLayout(); self.precheck_btn = QPushButton('前置检测'); self.precheck_btn.clicked.connect(self._precheck); self.save_btn = QPushButton('保存'); self.save_btn.clicked.connect(self._save_profile); self.delete_btn = QPushButton('删除'); self.delete_btn.clicked.connect(self._delete_profile)
        r1.addWidget(self.precheck_btn); r1.addWidget(self.save_btn); r1.addWidget(self.delete_btn)
        r2 = QHBoxLayout(); self.export_btn = QPushButton('导出打包命令'); self.export_btn.clicked.connect(self._export_command); self.build_btn = QPushButton('开始打包'); self.build_btn.clicked.connect(self._start_build); self.cancel_btn = QPushButton('取消'); self.cancel_btn.clicked.connect(self._cancel_build); self.cancel_btn.setEnabled(False)
        r2.addWidget(self.export_btn); r2.addWidget(self.build_btn); r2.addWidget(self.cancel_btn)
        layout.addWidget(self.platform_hint); layout.addWidget(self.progress_label); layout.addWidget(self.progress); layout.addLayout(r1); layout.addLayout(r2)
        return box

    def _build_profiles_group(self):
        box = QGroupBox('配置方案'); layout = QVBoxLayout(box)
        self.profile_list = QListWidget(); self.profile_list.itemDoubleClicked.connect(self._load_profile_from_list); layout.addWidget(self.profile_list, 1)
        return box

    def _build_build_tab(self):
        w = QWidget(); layout = QFormLayout(w)
        self.icon_edit = QLineEdit(); btn_icon = QPushButton('浏览'); btn_icon.clicked.connect(self._choose_icon)
        row = QHBoxLayout(); row.addWidget(self.icon_edit, 1); row.addWidget(btn_icon); layout.addRow('程序图标', row)
        self.hidden_imports_edit = QPlainTextEdit(); self.hidden_imports_edit.setMinimumHeight(90)
        self.exclude_modules_edit = QPlainTextEdit(); self.exclude_modules_edit.setMinimumHeight(90)
        self.data_files_edit = QPlainTextEdit(); self.data_files_edit.setMinimumHeight(90)
        self.compiler_combo = QComboBox(); self.compiler_combo.addItems(['', 'msvc', 'gcc', 'clang']); self.compiler_combo.currentTextChanged.connect(self._refresh_environment_status)
        self.lto_check = QCheckBox('启用链接时优化')
        self.plugins_edit = QLineEdit()
        self.custom_args_edit = QPlainTextEdit(); self.custom_args_edit.setMinimumHeight(90)
        layout.addRow('隐式导入模块', self.hidden_imports_edit); layout.addRow('排除模块', self.exclude_modules_edit); layout.addRow('资源文件', self.data_files_edit)
        layout.addRow('Nuitka 编译器', self.compiler_combo); layout.addRow('', self.lto_check); layout.addRow('插件', self.plugins_edit); layout.addRow('自定义参数', self.custom_args_edit)
        return w

    def _build_signing_tab(self):
        w = QWidget(); layout = QFormLayout(w)
        self.sign_enable_check = QCheckBox('启用程序签名'); self.persist_secret_check = QCheckBox('允许密钥信息保存至配置方案')
        self.cert_path_edit = QLineEdit(); self.cert_pass_edit = QLineEdit(); self.sign_tool_edit = QLineEdit(); self.timestamp_edit = QLineEdit(); self.dev_id_edit = QLineEdit(); self.entitlements_edit = QLineEdit()
        self.notarize_check = QCheckBox('启用公证认证'); self.apple_id_edit = QLineEdit(); self.apple_team_edit = QLineEdit(); self.apple_pass_edit = QLineEdit()
        layout.addRow('', self.sign_enable_check); layout.addRow('', self.persist_secret_check); layout.addRow('签名工具路径', self.sign_tool_edit)
        layout.addRow('证书路径', self.cert_path_edit); layout.addRow('证书密码', self.cert_pass_edit); layout.addRow('时间戳服务器', self.timestamp_edit)
        layout.addRow('开发者 ID', self.dev_id_edit); layout.addRow('权限授权文件', self.entitlements_edit); layout.addRow('', self.notarize_check)
        layout.addRow('苹果账号', self.apple_id_edit); layout.addRow('苹果团队 ID', self.apple_team_edit); layout.addRow('苹果应用专用密码', self.apple_pass_edit)
        return w

    def _build_environment_tab(self):
        w = QWidget(); layout = QVBoxLayout(w)
        self.env_status_text = QTextEdit(); self.env_status_text.setReadOnly(True)
        buttons = QHBoxLayout()
        self.install_pyinstaller_btn = QPushButton('安装 PyInstaller'); self.install_pyinstaller_btn.clicked.connect(lambda: self._install_package('pyinstaller'))
        self.install_nuitka_btn = QPushButton('安装 Nuitka'); self.install_nuitka_btn.clicked.connect(lambda: self._install_package('nuitka'))
        self.refresh_env_btn = QPushButton('刷新运行环境'); self.refresh_env_btn.clicked.connect(self._refresh_environment_status)
        buttons.addWidget(self.install_pyinstaller_btn); buttons.addWidget(self.install_nuitka_btn); buttons.addWidget(self.refresh_env_btn); buttons.addStretch(1)
        layout.addWidget(self.env_status_text, 1); layout.addLayout(buttons)
        return w

    def _build_results_tab(self):
        w = QWidget(); layout = QVBoxLayout(w)
        self.result_status = QLabel('尚未执行打包'); self.result_artifact = QLabel('-'); self.result_size = QLabel('-'); self.result_time = QLabel('-')
        layout.addWidget(self.result_status); layout.addWidget(self.result_artifact); layout.addWidget(self.result_size); layout.addWidget(self.result_time)
        self.result_command = QPlainTextEdit(); self.result_command.setReadOnly(True); self.result_command.setMinimumHeight(90)
        self.result_log = LogPanel(); self.result_log.setMinimumHeight(260)
        layout.addWidget(self.result_command); layout.addWidget(self.result_log, 1)
        return w

    def _build_settings_tab(self):
        w = QWidget(); layout = QFormLayout(w)
        self.default_output_edit = QLineEdit(); self.default_engine_combo = QComboBox(); self.default_engine_combo.addItems(['pyinstaller', 'nuitka']); self.default_target_combo = QComboBox(); self.default_target_combo.addItems(['windows', 'macos', 'linux']); self.default_auto_install_check = QCheckBox('默认开启自动安装依赖')
        btn = QPushButton('保存设置'); btn.clicked.connect(self._save_settings)
        layout.addRow('默认输出目录', self.default_output_edit); layout.addRow('默认打包引擎', self.default_engine_combo); layout.addRow('默认目标平台', self.default_target_combo); layout.addRow('', self.default_auto_install_check); layout.addRow('', btn)
        return w

    def _build_help_tab(self):
        w = QWidget(); layout = QVBoxLayout(w)
        help_text = QTextEdit(); help_text.setReadOnly(True); help_text.setPlainText('默认开启自动安装依赖\n\n1. 选择项目根目录与程序入口文件。\n2. 选用项目对应的 Python 解释器。\n3. 向该解释器安装 PyInstaller 或 Nuitka。\n4. 若使用 Nuitka，还需安装编译器工具链。\n5. 打包前先运行前置检测。\n\n自适应界面布局\n- 窗口缩小时，左侧区域自动滚动。\n- 右侧区域随窗口尺寸自适应拉伸。\n- 打包结果与日志面板自动适配大小。')
        self.log_panel = LogPanel()
        layout.addWidget(help_text, 1); layout.addWidget(self.log_panel, 1)
        return w

    def _set_defaults(self):
        self.target_combo.setCurrentText(current_platform())
        self.arch_combo.setCurrentText(arch_label() if arch_label() in ['x86_64', 'arm64'] else 'default')
        self._sync_platform_hint()

    def _apply_saved_settings(self):
        self.default_output_edit.setText(self.settings_repo.get('default_output_dir', ''))
        self.default_engine_combo.setCurrentText(self.settings_repo.get('default_engine', 'pyinstaller'))
        self.default_target_combo.setCurrentText(self.settings_repo.get('default_target', current_platform()))
        self.default_auto_install_check.setChecked(self.settings_repo.get('default_auto_install', '1') == '1')
        self.engine_combo.setCurrentText(self.default_engine_combo.currentText())
        self.target_combo.setCurrentText(self.default_target_combo.currentText())
        self.auto_install_check.setChecked(self.default_auto_install_check.isChecked())

    def _save_settings(self):
        self.settings_repo.set('default_output_dir', self.default_output_edit.text().strip())
        self.settings_repo.set('default_engine', self.default_engine_combo.currentText())
        self.settings_repo.set('default_target', self.default_target_combo.currentText())
        self.settings_repo.set('default_auto_install', '1' if self.default_auto_install_check.isChecked() else '0')
        self.log_panel.success('Settings saved.')

    def _load_templates(self):
        self.template_combo.clear(); self.template_combo.addItem('None', None)
        for tpl in self.template_repo.list_all():
            self.template_combo.addItem(tpl['name'], tpl['id'])

    def _apply_template(self):
        template_id = self.template_combo.currentData()
        if not template_id:
            return
        cfg = self.template_repo.load_config(int(template_id))
        if cfg:
            self.console_check.setChecked(cfg.console); self.onefile_check.setChecked(cfg.onefile); self.clean_check.setChecked(cfg.clean); self.lto_check.setChecked(cfg.lto); self.standalone_check.setChecked(cfg.standalone)

    def _sync_platform_hint(self):
        self.platform_hint.setText(f'当前系统: {current_platform()} | 已选目标平台: {self.target_combo.currentText()} | 二者不一致时，禁止执行打包')

    def _choose_project_root(self):
        path = QFileDialog.getExistingDirectory(self, '选择项目根目录')
        if not path:
            return
        self.project_root_edit.setText(path)
        self.output_dir_edit.setText(self.default_output_edit.text().strip() or os.path.join(path, 'dist'))
        info = self.project_service.inspect(path)
        self.app_name_edit.setText(info['name'])
        self.entry_file_combo.clear(); self.entry_file_combo.addItems(info['entry_candidates'])
        if info['entry_candidates']:
            self.entry_file_combo.setCurrentText(info['entry_candidates'][0])
        self._refresh_interpreters()
        self._ensure_project_saved_for_listing()

    def _choose_entry_file(self):
        path, _ = QFileDialog.getOpenFileName(self, '选择入口文件', self.project_root_edit.text() or os.getcwd(), 'Python Files (*.py)')
        if path:
            if self.entry_file_combo.findText(path) == -1:
                self.entry_file_combo.addItem(path)
            self.entry_file_combo.setCurrentText(path)

    def _choose_output_dir(self):
        path = QFileDialog.getExistingDirectory(self, '选择输出目录', self.output_dir_edit.text() or self.project_root_edit.text() or os.getcwd())
        if path:
            self.output_dir_edit.setText(path)

    def _choose_icon(self):
        path, _ = QFileDialog.getOpenFileName(self, '选择程序图标', self.project_root_edit.text() or os.getcwd(), '图标格式支持(*.ico *.icns *.png)')
        if path:
            self.icon_edit.setText(path)

    def _refresh_interpreters(self):
        self.python_combo.clear()
        items = self.env_service.detect_interpreters(self.project_root_edit.text())
        for item in items:
            label = f"{item['version']} | {item['type']} | {item['path']}"
            self.python_combo.addItem(('★ ' if item['recommended'] else '') + label, item['path'])
        if items:
            self.python_combo.setCurrentIndex(0)
        self._refresh_environment_status()

    def _parse_data_file_lines(self, text: str):
        items = []
        for line in text.splitlines():
            if '=>' in line:
                source, target = line.split('=>', 1)
                items.append(DataMapping(source.strip(), target.strip()))
        return items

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
        cfg.icon_path = self.icon_edit.text().strip()
        cfg.console = self.console_check.isChecked(); cfg.onefile = self.onefile_check.isChecked(); cfg.standalone = self.standalone_check.isChecked(); cfg.clean = self.clean_check.isChecked(); cfg.auto_install_deps = self.auto_install_check.isChecked()
        cfg.compiler = self.compiler_combo.currentText().strip(); cfg.lto = self.lto_check.isChecked()
        cfg.plugins = [x.strip() for x in self.plugins_edit.text().split(',') if x.strip()]
        cfg.hidden_imports = [x.strip() for x in self.hidden_imports_edit.toPlainText().splitlines() if x.strip()]
        cfg.exclude_modules = [x.strip() for x in self.exclude_modules_edit.toPlainText().splitlines() if x.strip()]
        cfg.data_files = self._parse_data_file_lines(self.data_files_edit.toPlainText())
        cfg.custom_args = split_custom_args(self.custom_args_edit.toPlainText())
        cfg.persist_secrets = self.persist_secret_check.isChecked()
        cfg.signing = SigningConfig(enabled=self.sign_enable_check.isChecked(), target_platform=cfg.target_platform, sign_tool_path=self.sign_tool_edit.text().strip(), certificate_path=self.cert_path_edit.text().strip(), certificate_password=self.cert_pass_edit.text(), timestamp_server=self.timestamp_edit.text().strip(), developer_id=self.dev_id_edit.text().strip(), entitlements_path=self.entitlements_edit.text().strip(), notarization_enabled=self.notarize_check.isChecked(), apple_id=self.apple_id_edit.text().strip(), apple_team_id=self.apple_team_edit.text().strip(), apple_app_password=self.apple_pass_edit.text())
        return cfg

    def _fill_form(self, cfg: BuildConfig):
        self.profile_name_edit.setText(cfg.profile_name); self.project_root_edit.setText(cfg.project_root)
        if self.entry_file_combo.findText(cfg.entry_file) == -1: self.entry_file_combo.addItem(cfg.entry_file)
        self.entry_file_combo.setCurrentText(cfg.entry_file); self._refresh_interpreters()
        idx = self.python_combo.findData(cfg.python_path)
        if idx >= 0: self.python_combo.setCurrentIndex(idx)
        self.engine_combo.setCurrentText(cfg.engine); self.target_combo.setCurrentText(cfg.target_platform); self.arch_combo.setCurrentText(cfg.target_arch); self.output_dir_edit.setText(cfg.output_dir); self.app_name_edit.setText(cfg.app_name); self.icon_edit.setText(cfg.icon_path)
        self.console_check.setChecked(cfg.console); self.onefile_check.setChecked(cfg.onefile); self.standalone_check.setChecked(cfg.standalone); self.clean_check.setChecked(cfg.clean); self.auto_install_check.setChecked(cfg.auto_install_deps)
        self.compiler_combo.setCurrentText(cfg.compiler); self.lto_check.setChecked(cfg.lto); self.plugins_edit.setText(', '.join(cfg.plugins)); self.hidden_imports_edit.setPlainText('\n'.join(cfg.hidden_imports)); self.exclude_modules_edit.setPlainText('\n'.join(cfg.exclude_modules)); self.data_files_edit.setPlainText('\n'.join(f'{x.source} => {x.target}' for x in cfg.data_files)); self.custom_args_edit.setPlainText(' '.join(cfg.custom_args))
        self.persist_secret_check.setChecked(cfg.persist_secrets); self.sign_enable_check.setChecked(cfg.signing.enabled); self.sign_tool_edit.setText(cfg.signing.sign_tool_path); self.cert_path_edit.setText(cfg.signing.certificate_path); self.cert_pass_edit.setText(cfg.signing.certificate_password); self.timestamp_edit.setText(cfg.signing.timestamp_server); self.dev_id_edit.setText(cfg.signing.developer_id); self.entitlements_edit.setText(cfg.signing.entitlements_path); self.notarize_check.setChecked(cfg.signing.notarization_enabled); self.apple_id_edit.setText(cfg.signing.apple_id); self.apple_team_edit.setText(cfg.signing.apple_team_id); self.apple_pass_edit.setText(cfg.signing.apple_app_password)
        self._refresh_environment_status()

    def _ensure_project_saved_for_listing(self):
        root = self.project_root_edit.text().strip()
        if not root: return
        self.current_project_id = self.project_repo.upsert(self.app_name_edit.text().strip() or os.path.basename(root), root)
        self._refresh_profile_list()

    def _refresh_profile_list(self):
        self.profile_list.clear()
        if not self.current_project_id: return
        for item in self.profile_repo.list_by_project(self.current_project_id):
            self.profile_list.addItem(f"{item['id']} | {item['profile_name']} | {item['engine']} | {item['target_platform']}")
    def _load_profile_from_list(self, item):
        profile_id = int(item.text().split('|', 1)[0].strip())
        cfg = self.profile_repo.load_config(profile_id)
        if cfg:
            self.current_profile_id = profile_id
            self._fill_form(cfg)
            self.log_panel.info(f'已加载配置方案 {cfg.profile_name}')
    def _save_profile(self):
        cfg = self._collect_config()
        if not cfg.project_root:
            QMessageBox.warning(self, '无法保存', '请先选择项目根目录。'); return
        self._ensure_project_saved_for_listing()
        self.current_profile_id = self.profile_repo.save(self.current_project_id, cfg, self.current_profile_id)
        self._refresh_profile_list(); self.log_panel.success(f'配置方案已保存 {cfg.profile_name}')
    def _delete_profile(self):
        if not self.current_profile_id:
            QMessageBox.information(self, '删除配置方案', '暂无已加载的配置方案可删除。'); return
        self.profile_repo.delete(self.current_profile_id); self.current_profile_id = None; self._refresh_profile_list(); self.log_panel.info('配置方案已删除！')
    def _precheck(self):
        cfg = self._collect_config()
        errors = self.validation.validate(cfg)
        report = ['前置检测通过' if not errors else '前置检测失败:\n- ' + '\n- '.join(errors)]
        for name, state, detail in self.env_service.environment_report(cfg.python_path, cfg.target_platform, cfg.compiler):
            report.append(f'{name}: {state} - {detail}')
        self.result_log.setPlainText('\n'.join(report)); self.tabs.setCurrentIndex(3)
    def _export_command(self):
        cfg = self._collect_config()
        try:
            command = self.command_export.export(cfg)
            self.result_command.setPlainText(command); self.log_panel.append_line('[命令已导出] ' + command); self.tabs.setCurrentIndex(3)
        except Exception as exc:
            QMessageBox.warning(self, '导出失败', str(exc))
    def _refresh_environment_status(self):
        python_path = self.python_combo.currentData() or (self.python_combo.currentText().split('|')[-1].strip() if self.python_combo.currentText() else '')
        rows = self.env_service.environment_report(python_path, self.target_combo.currentText(), self.compiler_combo.currentText().strip() if hasattr(self, 'compiler_combo') else '')
        if hasattr(self, 'env_status_text'):
            self.env_status_text.setPlainText('\n\n'.join(f'{name}: {state}\n  {detail}' for name, state, detail in rows))
    def _install_package(self, package_name: str):
        python_path = self.python_combo.currentData() or (self.python_combo.currentText().split('|')[-1].strip() if self.python_combo.currentText() else '')
        if not python_path or not os.path.exists(python_path):
            QMessageBox.warning(self, '安装依赖包', '请先选择有效的 Python 解释器！'); return
        ok, output = self.env_service.install_module(python_path, package_name)
        self.log_panel.append_line(output.strip()); self.result_log.append_line(output.strip()); self._refresh_environment_status()
        QMessageBox.information(self, '安装依赖包', f"{package_name} 安装 {'成功' if ok else '失败'}！")

    def _start_build(self):
        cfg = self._collect_config()
        errors = self.validation.validate(cfg, allow_cross_platform_save=False)
        if errors:
            self._show_build_failure(errors, ''); return
        self.log_panel.clear(); self.result_log.clear(); self.result_status.setText('正在运行'); self.result_artifact.setText('-'); self.result_size.setText('-'); self.result_time.setText('-')
        self.worker_thread = QThread(self); self.worker = BuildWorker(cfg); self.worker.moveToThread(self.worker_thread)
        self.worker_thread.started.connect(self.worker.run); self.worker.log.connect(self.log_panel.append_line); self.worker.log.connect(self.result_log.append_line); self.worker.stage.connect(self._on_stage); self.worker.finished.connect(self._on_finished)
        self.worker.finished.connect(self.worker_thread.quit); self.worker.finished.connect(self.worker.deleteLater); self.worker_thread.finished.connect(self.worker_thread.deleteLater)
        self.build_btn.setEnabled(False); self.cancel_btn.setEnabled(True); self.tabs.setCurrentIndex(3); self.worker_thread.start()
    def _cancel_build(self):
        if self.worker: self.worker.cancel(); self.log_panel.append_line('已请求取消任务...')
    def _on_stage(self, text: str, value: int):
        self.progress_label.setText(text); self.progress.setValue(value)
    def _on_finished(self, success: bool, data: dict):
        self.build_btn.setEnabled(True); self.cancel_btn.setEnabled(False)
        if success:
            artifact = data.get('artifact_path', '')
            self.result_status.setText('成功'); self.result_artifact.setText(artifact or '-'); self.result_size.setText(f"{round(data.get('artifact_size', 0)/(1024*1024), 2)} MB"); self.result_time.setText(f"{data.get('seconds', 0)} s"); self.result_command.setPlainText(data.get('command', '')); self.log_panel.success('打包完成')
        else:
            self._show_build_failure(data.get('errors', ['Unknown failure']), data.get('log', ''))
        self.tabs.setCurrentIndex(3)
    def _show_build_failure(self, errors, log):
        self.progress.setValue(0); msg = '\n'.join(errors); self.result_status.setText('失败'); self.result_artifact.setText('-'); self.result_size.setText('-'); self.result_time.setText('-'); self.result_log.setPlainText(log or msg); self.log_panel.error(msg); QMessageBox.warning(self, '打包失败', msg)

def run():
    app = QApplication([])
    app.setStyleSheet(THEME)
    window = MainWindow()
    window.show()
    app.exec()
