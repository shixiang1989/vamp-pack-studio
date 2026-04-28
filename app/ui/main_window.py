from __future__ import annotations
import os
from pathlib import Path
from PySide6.QtCore import QThread, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame,
    QGroupBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow,
    QMessageBox, QPushButton, QPlainTextEdit, QProgressBar, QScrollArea,
    QSizePolicy, QSplitter, QVBoxLayout, QWidget, QDialogButtonBox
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

# 导入弹窗类
from app.ui.dialogs.build_dialog import BuildOptionsDialog
from app.ui.dialogs.signing_dialog import SigningConfigDialog
from app.ui.dialogs.environment_dialog import EnvironmentDialog
from app.ui.dialogs.settings_dialog import SettingsDialog
from app.ui.dialogs.help_dialog import HelpDialog

from app.utils.command_utils import split_custom_args
from app.utils.platform_utils import arch_label, current_platform
from app.utils import auto_detect_resource_dirs


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('VampPack Studio V3')
        self.resize(1500, 940)
        self.setMinimumSize(1120, 720)

        # 数据库和服务初始化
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

        # 状态变量
        self.current_project_id = None
        self.current_profile_id = None
        self.worker_thread = None
        self.worker = None
        self.current_config = BuildConfig()  # 当前配置对象
        self._dialogs = []  # 打开的弹窗列表

        # 先初始化UI控件
        self._init_ui_components()

        # 构建UI布局
        self._build_ui()

        # 加载数据
        self._load_templates()
        self._apply_saved_settings()
        self._set_defaults()
        self._refresh_environment_status()

    def _init_ui_components(self):
        """初始化UI组件（不涉及布局）"""
        # 初始化需要在构建UI之前创建的组件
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

        # 复选框控件
        self.console_check = QCheckBox('控制台模式')
        self.onefile_check = QCheckBox('单文件打包输出')
        self.standalone_check = QCheckBox('Nuitka 独立打包')
        self.clean_check = QCheckBox('纯净打包')
        self.auto_install_check = QCheckBox('自动安装依赖库')
        self.lto_check = QCheckBox('LTO优化')  # 添加缺失的lto_check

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

        # 初始化按钮
        self.precheck_btn = QPushButton('前置检测')
        self.save_btn = QPushButton('保存')
        self.delete_btn = QPushButton('删除')
        self.export_btn = QPushButton('导出打包命令')
        self.build_btn = QPushButton('开始打包')
        self.cancel_btn = QPushButton('取消')

    def _build_ui(self):
        """构建主界面"""
        root = QWidget()
        main_layout = QVBoxLayout(root)  # 主布局：垂直布局
        main_layout.setContentsMargins(10, 10, 10, 10)  # 设置边距
        main_layout.setSpacing(10)  # 设置间距

        # === 第一行：三个组框横向并排 ===
        top_row = QWidget()
        top_layout = QHBoxLayout(top_row)  # 水平布局
        top_layout.setSpacing(10)

        # 创建三个组框（排除配置方案）
        project_group = self._build_project_group()
        engine_group = self._build_engine_group()
        actions_group = self._build_actions_group()

        # 设置每个组框的拉伸比例
        top_layout.addWidget(project_group, 2)  # 项目组框占2份
        top_layout.addWidget(engine_group, 2)  # 打包模式组框占2份
        top_layout.addWidget(actions_group, 1)  # 操作组框占1份

        # === 第二行：配置方案 + 打包结果（左右布局） ===
        bottom_row = QWidget()
        bottom_layout = QHBoxLayout(bottom_row)
        bottom_layout.setSpacing(10)

        # 左侧：配置方案组框
        profiles_group = self._build_profiles_group()
        bottom_layout.addWidget(profiles_group, 1)  # 配置方案占1份

        # 右侧：打包结果组框
        results_group = QGroupBox('打包结果')
        results_layout = QVBoxLayout(results_group)
        results_widget = self._build_results_tab()
        results_layout.addWidget(results_widget, 1)
        bottom_layout.addWidget(results_group, 3)  # 打包结果占3份

        # === 将两行添加到主布局 ===
        main_layout.addWidget(top_row, 1)  # 第一行占1份高度
        main_layout.addWidget(bottom_row, 3)  # 第二行占3份高度（打包结果需要更多空间）

        self.setCentralWidget(root)

        # === 菜单栏 ===
        self._build_menubar()

    def _build_menubar(self):
        """构建菜单栏"""
        menubar = self.menuBar()

        # 文件菜单（保持下拉菜单）
        file_menu = menubar.addMenu('文件')

        act_save = QAction('保存配置', self)
        act_save.triggered.connect(self._save_profile)
        act_save.setStatusTip('保存当前配置')
        act_save.setToolTip('保存当前配置')
        file_menu.addAction(act_save)

        act_export = QAction('导出命令', self)
        act_export.triggered.connect(self._export_command)
        act_export.setStatusTip('导出打包命令到剪贴板')
        act_export.setToolTip('导出打包命令到剪贴板')
        file_menu.addAction(act_export)

        file_menu.addSeparator()

        act_exit = QAction('退出', self)
        act_exit.triggered.connect(self.close)
        act_exit.setStatusTip('退出应用程序')
        act_exit.setToolTip('退出应用程序')
        file_menu.addAction(act_exit)

        # 构建选项（直接点击弹出）
        build_action = QAction('构建选项', self)
        build_action.triggered.connect(self._show_build_dialog)
        build_action.setStatusTip('打开构建选项配置弹窗')
        build_action.setToolTip('打开构建选项配置弹窗')
        menubar.addAction(build_action)

        # 签名设置（直接点击弹出）
        signing_action = QAction('签名设置', self)
        signing_action.triggered.connect(self._show_signing_dialog)
        signing_action.setStatusTip('打开程序签名设置弹窗')
        signing_action.setToolTip('打开程序签名设置弹窗')
        menubar.addAction(signing_action)

        # 环境检查（直接点击弹出）
        env_action = QAction('环境检查', self)
        env_action.triggered.connect(self._show_environment_dialog)
        env_action.setShortcut('F5')
        env_action.setStatusTip('F5 - 打开运行环境检查弹窗')
        env_action.setToolTip('F5 - 打开运行环境检查弹窗')
        menubar.addAction(env_action)

        # 应用设置（直接点击弹出）
        settings_action = QAction('应用设置', self)
        settings_action.triggered.connect(self._show_settings_dialog)
        settings_action.setStatusTip('打开应用程序设置弹窗')
        settings_action.setToolTip('打开应用程序设置弹窗')
        menubar.addAction(settings_action)

        # 使用帮助（直接点击弹出）
        help_action = QAction('使用帮助', self)
        help_action.triggered.connect(self._show_help_dialog)
        help_action.setStatusTip('打开使用帮助文档弹窗')
        help_action.setToolTip('打开使用帮助文档弹窗')
        menubar.addAction(help_action)

        # 启用状态栏显示状态提示
        self.statusBar().show()

    def _build_project_group(self):
        """构建项目组框"""
        box = QGroupBox('项目')
        layout = QFormLayout(box)
        layout.setSpacing(14)  # 减少行间距
        layout.setContentsMargins(10, 25, 10, 15)

        # 项目根目录
        btn_root = QPushButton('浏览')
        btn_root.clicked.connect(self._choose_project_root)
        row1 = QHBoxLayout()
        row1.addWidget(self.project_root_edit, 1)
        row1.addWidget(btn_root)
        root_label = QLabel('项目根目录')
        layout.addRow(root_label, row1)

        # 配置方案名称
        self.profile_name_edit.setText('默认')
        profile_label = QLabel('配置方案名称')
        layout.addRow(profile_label, self.profile_name_edit)

        # 入口文件
        self.entry_file_combo.setEditable(True)
        btn_entry = QPushButton('选择')
        btn_entry.clicked.connect(self._choose_entry_file)
        row2 = QHBoxLayout()
        row2.addWidget(self.entry_file_combo, 1)
        row2.addWidget(btn_entry)
        entry_label = QLabel('入口文件')
        entry_label.setStyleSheet("""
            border: none; 
            background-color: transparent;
            font-size: 14px;
        """)
        layout.addRow(entry_label, row2)

        # Python解释器
        self.python_combo.setEditable(True)
        btn_py = QPushButton('自动检测')
        btn_py.clicked.connect(self._refresh_interpreters)
        row3 = QHBoxLayout()
        row3.addWidget(self.python_combo, 1)
        row3.addWidget(btn_py)
        layout.addRow('Python 解释器', row3)

        # 输出目录
        btn_out = QPushButton('浏览')
        btn_out.clicked.connect(self._choose_output_dir)
        row4 = QHBoxLayout()
        row4.addWidget(self.output_dir_edit, 1)
        row4.addWidget(btn_out)
        layout.addRow('输出目录', row4)

        # 应用名称
        layout.addRow('应用名称', self.app_name_edit)

        # 添加弹性空间使高度与其他组框一致
        layout.addRow('', QWidget())

        return box

    def _build_engine_group(self):
        """构建打包模式组框"""
        box = QGroupBox('打包模式')
        layout = QFormLayout(box)
        layout.setSpacing(14)
        layout.setContentsMargins(10, 25, 10, 15)

        # 打包引擎
        self.engine_combo.addItems(['pyinstaller', 'nuitka'])
        self.engine_combo.currentTextChanged.connect(self._refresh_environment_status)
        layout.addRow('打包引擎', self.engine_combo)

        # 目标操作系统
        self.target_combo.addItems(['windows', 'macos', 'linux'])
        self.target_combo.currentTextChanged.connect(self._sync_platform_hint)
        layout.addRow('目标操作系统', self.target_combo)

        # 系统架构
        self.arch_combo.addItems(['default', 'x86_64', 'arm64', 'universal'])
        layout.addRow('系统架构', self.arch_combo)

        # 模板
        self.template_combo.currentIndexChanged.connect(self._apply_template)
        layout.addRow('模板', self.template_combo)

        self.engine_combo.currentTextChanged.connect(self._sync_engine_logic)

        # 选项复选框 - 两列三行布局
        options_widget = QWidget()
        options_grid = QGridLayout(options_widget)
        options_grid.setSpacing(4)
        options_grid.setContentsMargins(0, 0, 0, 0)

        # 设置复选框样式
        checkbox_style = """
            QCheckBox {
                spacing: 6px;
                padding: 3px 5px;
                border-radius: 4px;
            }
            QCheckBox:hover {
                background-color: #2a2a2a;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 3px;
                border: 1px solid #555;
                background-color: #1e1e1e;
            }
            QCheckBox::indicator:checked {
                background-color: #0078d4;
                border-color: #0078d4;
            }
            QCheckBox::indicator:hover {
                border-color: #888;
            }
        """

        # 第一行
        self.console_check.setText('🖥️ 控制台模式')
        self.console_check.setChecked(False)
        self.console_check.setStyleSheet(checkbox_style)
        options_grid.addWidget(self.console_check, 0, 0)

        self.onefile_check.setText('📦 单文件打包')
        self.onefile_check.setChecked(False)
        self.onefile_check.setStyleSheet(checkbox_style)
        options_grid.addWidget(self.onefile_check, 0, 1)

        # 第二行
        self.standalone_check.setText('🔧 Nuitka 独立打包')
        self.standalone_check.setChecked(False)
        self.standalone_check.setStyleSheet(checkbox_style)
        options_grid.addWidget(self.standalone_check, 1, 0)

        self.clean_check.setText('🧹 纯净打包')
        self.clean_check.setChecked(False)
        self.clean_check.setStyleSheet(checkbox_style)
        options_grid.addWidget(self.clean_check, 1, 1)

        # 第三行
        self.auto_install_check.setText('📥 自动安装依赖')
        self.auto_install_check.setChecked(False)
        self.auto_install_check.setStyleSheet(checkbox_style)
        options_grid.addWidget(self.auto_install_check, 2, 0)

        self.lto_check.setText('⚡ LTO 优化')
        self.lto_check.setChecked(False)
        self.lto_check.setStyleSheet(checkbox_style)
        options_grid.addWidget(self.lto_check, 2, 1)

        layout.addRow('选项', options_widget)

        return box

    def _build_actions_group(self):
        """构建操作组框"""
        box = QGroupBox('操作')
        layout = QVBoxLayout(box)
        layout.setSpacing(14)
        layout.setContentsMargins(10, 25, 10, 15)

        # 平台提示
        self.platform_hint.setText('')
        self.platform_hint.setWordWrap(True)
        layout.addWidget(self.platform_hint)

        # 进度标签和进度条
        self.progress.setValue(0)
        layout.addWidget(self.progress_label)
        layout.addWidget(self.progress)

        # 按钮区域
        buttons_widget = QWidget()
        buttons_layout = QVBoxLayout(buttons_widget)
        buttons_layout.setSpacing(6)

        # 第一行按钮
        r1 = QHBoxLayout()
        self.precheck_btn.clicked.connect(self._precheck)
        self.save_btn.clicked.connect(self._save_profile)
        self.delete_btn.clicked.connect(self._delete_profile)
        r1.addWidget(self.precheck_btn)
        r1.addWidget(self.save_btn)
        r1.addWidget(self.delete_btn)
        buttons_layout.addLayout(r1)

        # 第二行按钮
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

        # 添加弹性空间
        layout.addStretch()

        return box

    def _build_profiles_group(self):
        """构建配置方案组框"""
        box = QGroupBox('配置方案')
        layout = QVBoxLayout(box)
        layout.setSpacing(14)
        layout.setContentsMargins(10, 25, 10, 15)

        # 添加操作按钮行
        btn_row = QHBoxLayout()

        add_btn = QPushButton('＋ 新建')
        add_btn.setToolTip('创建新的配置方案')
        add_btn.clicked.connect(self._create_new_profile)
        btn_row.addWidget(add_btn, 1)

        refresh_btn = QPushButton('↻ 刷新')
        refresh_btn.setToolTip('刷新配置方案列表')
        refresh_btn.clicked.connect(self._refresh_profile_list)
        btn_row.addWidget(refresh_btn, 1)

        layout.addLayout(btn_row)

        # 配置方案列表
        self.profile_list.setMinimumHeight(120)
        self.profile_list.itemDoubleClicked.connect(self._load_profile_from_list)
        layout.addWidget(self.profile_list, 1)

        return box

    def _create_new_profile(self):
        """创建新的配置方案"""
        # 清空当前表单
        self.profile_name_edit.setText('新配置方案')
        self.current_profile_id = None

        # 清空结果区域
        self.result_status.setText('尚未执行打包')
        self.result_artifact.setText('-')
        self.result_size.setText('-')
        self.result_time.setText('-')
        self.result_command.clear()
        self.result_log.clear()

        self.result_log.info('已创建新的配置方案')

    def _build_results_tab(self):
        """构建打包结果面板（无边框版本）"""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # 结果状态信息（水平排列）
        status_widget = QWidget()
        status_layout = QHBoxLayout(status_widget)
        status_layout.setContentsMargins(0, 0, 0, 0)

        # 状态标签
        status_label = QLabel('状态:')
        status_label.setStyleSheet("font-weight: bold; color: #e0e0e0;")
        status_layout.addWidget(status_label)
        status_layout.addWidget(self.result_status)
        status_layout.addStretch()

        # 文件信息
        file_label = QLabel('输出文件:')
        file_label.setStyleSheet("font-weight: bold; color: #e0e0e0;")
        status_layout.addWidget(file_label)
        status_layout.addWidget(self.result_artifact)
        status_layout.addStretch()

        # 大小
        size_label = QLabel('大小:')
        size_label.setStyleSheet("font-weight: bold; color: #e0e0e0;")
        status_layout.addWidget(size_label)
        status_layout.addWidget(self.result_size)
        status_layout.addStretch()

        # 耗时
        time_label = QLabel('耗时:')
        time_label.setStyleSheet("font-weight: bold; color: #e0e0e0;")
        status_layout.addWidget(time_label)
        status_layout.addWidget(self.result_time)

        layout.addWidget(status_widget)

        # 分隔线
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setObjectName('horizontalSeparator')
        layout.addWidget(separator)

        # 打包命令和日志区域（左右布局）
        result_content = QWidget()
        result_content_layout = QHBoxLayout(result_content)
        result_content_layout.setContentsMargins(0, 0, 0, 0)
        result_content_layout.setSpacing(8)

        # 左侧：打包命令
        command_widget = QWidget()
        command_layout = QVBoxLayout(command_widget)
        command_layout.setContentsMargins(0, 0, 0, 0)

        command_title = QLabel('📋 打包命令')
        command_title.setStyleSheet("font-weight: bold; font-size: 12px; color: #6a9955; padding-bottom: 4px;")
        command_layout.addWidget(command_title)

        self.result_command.setReadOnly(True)
        self.result_command.setMinimumHeight(120)
        self.result_command.setStyleSheet("""
            QPlainTextEdit {
                background-color: #1e1e1e;
                color: #d4d4d4;
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                padding: 8px;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 12px;
            }
        """)
        command_layout.addWidget(self.result_command, 1)

        result_content_layout.addWidget(command_widget, 1)

        # 右侧：执行日志
        log_widget = QWidget()
        log_layout = QVBoxLayout(log_widget)
        log_layout.setContentsMargins(0, 0, 0, 0)

        log_title = QLabel('📝 执行日志')
        log_title.setStyleSheet("font-weight: bold; font-size: 12px; color: #569cd6; padding-bottom: 4px;")
        log_layout.addWidget(log_title)

        self.result_log.setMinimumHeight(120)
        log_layout.addWidget(self.result_log, 1)

        result_content_layout.addWidget(log_widget, 1)

        layout.addWidget(result_content, 1)

        return w

    def _set_defaults(self):
        """设置默认值"""
        # 默认选择 PyInstaller 引擎
        self.engine_combo.setCurrentText('pyinstaller')

        # 确保 PyInstaller 时，Nuitka相关选项是可选的
        self.standalone_check.setEnabled(True)  # 启用Nuitka独立打包
        self.lto_check.setEnabled(True)  # 启用LTO优化

        # 如果选择的是 PyInstaller，禁用LTO和Standalone
        if self.engine_combo.currentText() == 'pyinstaller':
            self.standalone_check.setEnabled(False)
            self.lto_check.setEnabled(False)

        # 其他默认设置
        self.target_combo.setCurrentText(current_platform())
        self.arch_combo.setCurrentText(
            arch_label() if arch_label() in ['x86_64', 'arm64'] else 'default'
        )
        self._sync_platform_hint()
        self._sync_engine_logic()

    def _apply_saved_settings(self):
        """应用保存的设置"""
        self.default_output_dir = self.settings_repo.get('default_output_dir', '')
        self.default_engine = self.settings_repo.get('default_engine', 'pyinstaller')
        self.default_target = self.settings_repo.get('default_target', current_platform())
        self.default_auto_install = self.settings_repo.get('default_auto_install', '1') == '1'

        # 应用到当前配置
        self.engine_combo.setCurrentText(self.default_engine)
        self.target_combo.setCurrentText(self.default_target)
        self.auto_install_check.setChecked(self.default_auto_install)

    def _load_templates(self):
        """加载模板"""
        self.template_combo.clear()
        self.template_combo.addItem('None', None)
        for tpl in self.template_repo.list_all():
            self.template_combo.addItem(tpl['name'], tpl['id'])

    def _apply_template(self):
        """应用模板"""
        template_id = self.template_combo.currentData()
        if not template_id:
            return
        cfg = self.template_repo.load_config(int(template_id))
        if cfg:
            self.console_check.setChecked(cfg.console)
            self.onefile_check.setChecked(cfg.onefile)
            self.clean_check.setChecked(cfg.clean)
            self.standalone_check.setChecked(cfg.standalone)

            # 检查lto_check是否存在
            if hasattr(self, 'lto_check'):
                self.lto_check.setChecked(cfg.lto)
            else:
                # 如果lto_check不存在，记录日志但不报错
                print(f"警告: lto_check控件不存在，跳过LTO设置 (lto={cfg.lto})")

            # 检查是否是PyInstaller，如果是，禁用Nuitka独立打包和LTO优化选项
            self._sync_engine_logic()  # 确保根据当前选择的引擎禁用相关选项

    def _sync_platform_hint(self):
        """同步平台提示"""
        self.platform_hint.setText(
            f'当前系统: {current_platform()}\n'
            f'目标平台: {self.target_combo.currentText()}\n'
            f'二者不一致时，禁止执行打包'
        )

    def _choose_project_root(self):
        """选择项目根目录"""
        path = QFileDialog.getExistingDirectory(self, '选择项目根目录')
        if not path:
            return

        self.project_root_edit.setText(path)

        # 设置默认输出目录
        if self.default_output_dir:
            self.output_dir_edit.setText(self.default_output_dir)
        else:
            self.output_dir_edit.setText(os.path.join(path, 'dist'))

        # 获取项目信息
        info = self.project_service.inspect(path)
        self.app_name_edit.setText(info['name'])

        # 更新入口文件列表
        self.entry_file_combo.clear()
        self.entry_file_combo.addItems(info['entry_candidates'])
        if info['entry_candidates']:
            self.entry_file_combo.setCurrentText(info['entry_candidates'][0])

        # 自动识别资源文件夹
        resources = auto_detect_resource_dirs(path)
        if resources:
            # 每个 target 换行显示
            self.result_log.info(
                "自动检测到资源文件夹:\n" +
                ', \n'.join(r.target for r in resources)
            )
            self.current_config.data_files = resources

        # 刷新解释器列表
        self._refresh_interpreters()

        # 确保项目已保存以便列出配置方案
        self._ensure_project_saved_for_listing()

    def _choose_entry_file(self):
        """选择入口文件"""
        path, _ = QFileDialog.getOpenFileName(
            self,
            '选择入口文件',
            self.project_root_edit.text() or os.getcwd(),
            'Python Files (*.py)'
        )
        if path:
            if self.entry_file_combo.findText(path) == -1:
                self.entry_file_combo.addItem(path)
            self.entry_file_combo.setCurrentText(path)

    def _choose_output_dir(self):
        """选择输出目录"""
        path = QFileDialog.getExistingDirectory(
            self,
            '选择输出目录',
            self.output_dir_edit.text() or self.project_root_edit.text() or os.getcwd()
        )
        if path:
            self.output_dir_edit.setText(path)

    def _refresh_interpreters(self):
        """刷新解释器列表"""
        self.python_combo.clear()
        items = self.env_service.detect_interpreters(self.project_root_edit.text())
        for item in items:
            label = f"{item['version']} | {item['type']} | {item['path']}"
            self.python_combo.addItem(
                ('★ ' if item['recommended'] else '') + label,
                item['path']
            )
        if items:
            self.python_combo.setCurrentIndex(0)
        self._refresh_environment_status()

    @staticmethod
    def _parse_data_file_lines(text: str):
        """解析数据文件行"""
        items = []
        for line in text.splitlines():
            if '=>' in line:
                source, target = line.split('=>', 1)
                items.append(DataMapping(source.strip(), target.strip()))
        return items

    def _collect_config(self):
        """收集当前配置"""
        cfg = BuildConfig()

        # 基本信息
        cfg.profile_name = self.profile_name_edit.text().strip() or 'Default'
        cfg.project_root = self.project_root_edit.text().strip()
        cfg.project_name = os.path.basename(cfg.project_root.rstrip('/\\')) if cfg.project_root else ''
        cfg.entry_file = self.entry_file_combo.currentText().strip()
        cfg.python_path = self.python_combo.currentData() or self.python_combo.currentText().split('|')[-1].strip()

        # 打包设置
        cfg.engine = self.engine_combo.currentText().strip()
        cfg.target_platform = self.target_combo.currentText().strip()
        cfg.target_arch = self.arch_combo.currentText().strip()
        cfg.output_dir = self.output_dir_edit.text().strip()
        cfg.app_name = self.app_name_edit.text().strip() or cfg.project_name

        # 选项
        cfg.console = self.console_check.isChecked()
        cfg.onefile = self.onefile_check.isChecked()
        cfg.standalone = self.standalone_check.isChecked()
        cfg.clean = self.clean_check.isChecked()
        cfg.auto_install_deps = self.auto_install_check.isChecked()

        # 从当前配置对象获取弹窗中的设置
        cfg.icon_path = self.current_config.icon_path
        cfg.compiler = self.current_config.compiler
        cfg.lto = self.lto_check.isChecked()  # 确保包含lto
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
        """填充表单"""
        # 基本信息
        self.profile_name_edit.setText(cfg.profile_name)
        self.project_root_edit.setText(cfg.project_root)

        # 入口文件
        if self.entry_file_combo.findText(cfg.entry_file) == -1:
            self.entry_file_combo.addItem(cfg.entry_file)
        self.entry_file_combo.setCurrentText(cfg.entry_file)

        # 刷新解释器并选择
        self._refresh_interpreters()
        idx = self.python_combo.findData(cfg.python_path)
        if idx >= 0:
            self.python_combo.setCurrentIndex(idx)

        # 打包设置
        self.engine_combo.setCurrentText(cfg.engine)
        self.target_combo.setCurrentText(cfg.target_platform)
        self.arch_combo.setCurrentText(cfg.target_arch)
        self.output_dir_edit.setText(cfg.output_dir)
        self.app_name_edit.setText(cfg.app_name)

        # 选项
        self.console_check.setChecked(cfg.console)
        self.onefile_check.setChecked(cfg.onefile)
        self.standalone_check.setChecked(cfg.standalone)
        self.clean_check.setChecked(cfg.clean)
        self.auto_install_check.setChecked(cfg.auto_install_deps)

        # 设置LTO选项（如果控件存在）
        if hasattr(self, 'lto_check'):
            self.lto_check.setChecked(cfg.lto)

        # 更新当前配置对象
        self.current_config = cfg

        # 刷新环境状态
        self._refresh_environment_status()

    def _ensure_project_saved_for_listing(self):
        """确保项目已保存以便列出配置方案"""
        root = self.project_root_edit.text().strip()
        if not root:
            return

        project_name = self.app_name_edit.text().strip() or os.path.basename(root)
        self.current_project_id = self.project_repo.upsert(project_name, root)
        self._refresh_profile_list()

    def _refresh_profile_list(self):
        """刷新配置方案列表"""
        self.profile_list.clear()
        if not self.current_project_id:
            return

        for item in self.profile_repo.list_by_project(self.current_project_id):
            self.profile_list.addItem(
                f"{item['id']} | {item['profile_name']} | "
                f"{item['engine']} | {item['target_platform']}"
            )

    def _load_profile_from_list(self, item):
        """从列表加载配置方案"""
        profile_id = int(item.text().split('|', 1)[0].strip())
        cfg = self.profile_repo.load_config(profile_id)
        if cfg:
            self.current_profile_id = profile_id
            self._fill_form(cfg)
            self.result_log.info(f'已加载配置方案 {cfg.profile_name}')

    def _save_profile(self):
        """保存配置方案"""
        cfg = self._collect_config()
        if not cfg.project_root:
            QMessageBox.warning(self, '无法保存', '请先选择项目根目录。')
            return

        self._ensure_project_saved_for_listing()
        self.current_profile_id = self.profile_repo.save(
            self.current_project_id,
            cfg,
            self.current_profile_id
        )
        self._refresh_profile_list()
        self.result_log.success(f'配置方案已保存 {cfg.profile_name}')

    def _delete_profile(self):
        """删除配置方案"""
        if not self.current_profile_id:
            QMessageBox.information(self, '删除配置方案', '暂无已加载的配置方案可删除。')
            return

        self.profile_repo.delete(self.current_profile_id)
        self.current_profile_id = None
        self._refresh_profile_list()
        self.result_log.info('配置方案已删除！')

    def _precheck(self):
        """前置检测"""
        cfg = self._collect_config()
        errors = self.validation.validate(cfg)

        report = []
        if not errors:
            report.append('前置检测通过')
        else:
            report.append('前置检测失败:\n- ' + '\n- '.join(errors))

        # 环境报告
        for name, state, detail in self.env_service.environment_report(
                cfg.python_path, cfg.target_platform, cfg.compiler
        ):
            report.append(f'{name}: {state} - {detail}')

        self.result_log.setPlainText('\n'.join(report))

    def _export_command(self):
        """导出打包命令"""
        cfg = self._collect_config()
        try:
            command = self.command_export.export(cfg)
            self.result_command.setPlainText(command)
            self.result_log.append_line('[命令已导出] ' + command)
        except Exception as exc:
            QMessageBox.warning(self, '导出失败', str(exc))

    def _refresh_environment_status(self):
        """刷新环境状态"""
        python_path = (
                self.python_combo.currentData() or
                (self.python_combo.currentText().split('|')[-1].strip()
                 if self.python_combo.currentText() else '')
        )

        rows = self.env_service.environment_report(
            python_path,
            self.target_combo.currentText(),
            self.current_config.compiler if hasattr(self, 'current_config') else ''
        )

        # 更新环境状态显示（如果有环境对话框打开）
        for dialog in self._dialogs:
            if isinstance(dialog, EnvironmentDialog):
                dialog._refresh_environment()

        # ===== 弹窗相关方法 =====

    def _show_build_dialog(self):
        """显示构建选项弹窗"""
        dialog = BuildOptionsDialog(self)
        dialog.load_config(self.current_config)
        dialog.configUpdated.connect(self._on_config_updated)
        dialog.show()
        self._dialogs.append(dialog)

        # 对话框关闭时从列表中移除
        dialog.finished.connect(
            lambda: self._dialogs.remove(dialog) if dialog in self._dialogs else None
        )

    def _show_signing_dialog(self):
        """显示签名设置弹窗"""
        dialog = SigningConfigDialog(self)
        dialog.load_config(self.current_config)
        dialog.configUpdated.connect(self._on_config_updated)
        dialog.show()
        self._dialogs.append(dialog)

        dialog.finished.connect(
            lambda: self._dialogs.remove(dialog) if dialog in self._dialogs else None
        )

    def _show_environment_dialog(self):
        """显示环境检查弹窗"""
        dialog = EnvironmentDialog(self)
        dialog.set_env_service(self.env_service)
        dialog.load_config(self.current_config)
        dialog.show()
        self._dialogs.append(dialog)

        dialog.finished.connect(
            lambda: self._dialogs.remove(dialog) if dialog in self._dialogs else None
        )

    def _show_settings_dialog(self):
        """显示应用设置弹窗"""
        dialog = SettingsDialog(self)
        dialog.load_settings(self.settings_repo)

        # 设置对话框的特殊处理
        def on_settings_applied():
            settings = dialog.get_settings()
            self._save_settings_from_dialog(settings)

        def on_settings_accepted():
            settings = dialog.get_settings()
            self._save_settings_from_dialog(settings)
            dialog.accept()

        # 连接按钮
        dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Apply).clicked.connect(
            on_settings_applied
        )
        dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Ok).clicked.connect(
            on_settings_accepted
        )

        dialog.show()
        self._dialogs.append(dialog)

        dialog.finished.connect(
            lambda: self._dialogs.remove(dialog) if dialog in self._dialogs else None
        )

    def _show_help_dialog(self):
        """显示帮助弹窗"""
        dialog = HelpDialog(self)
        dialog.show()
        self._dialogs.append(dialog)

        dialog.finished.connect(
            lambda: self._dialogs.remove(dialog) if dialog in self._dialogs else None
        )

    def _on_config_updated(self, changes: dict):
        """配置更新处理"""
        # 更新当前配置对象
        for key, value in changes.items():
            if key == 'signing':
                # 处理签名配置
                for sign_key, sign_value in value.items():
                    setattr(self.current_config.signing, sign_key, sign_value)
            else:
                setattr(self.current_config, key, value)

        # 刷新环境状态
        self._refresh_environment_status()

        # 记录日志
        self.result_log.info(f'配置已更新: {", ".join(changes.keys())}')

    def _save_settings_from_dialog(self, settings: dict):
        """从设置对话框保存设置"""
        for key, value in settings.items():
            self.settings_repo.set(key, value)

        # 更新当前设置
        self.default_output_dir = settings.get('default_output_dir', '')
        self.default_engine = settings.get('default_engine', 'pyinstaller')
        self.default_target = settings.get('default_target', current_platform())
        self.default_auto_install = settings.get('default_auto_install', '1') == '1'

        self.result_log.success('应用设置已保存')

        # ===== 打包相关方法 =====

    def _start_build(self):
        """开始打包"""
        cfg = self._collect_config()
        errors = self.validation.validate(cfg, allow_cross_platform_save=False)
        if errors:
            self._show_build_failure(errors, '')
            return

        # 新增：当选择 Nuitka 时，开始打包前再做一次阻断型校验
        if cfg.engine.lower() == 'nuitka':
            if not self._check_nuitka_environment_before_build(cfg):
                return

        # 清空日志和结果
        self.result_log.clear()
        self.result_status.setText('正在运行')
        self.result_artifact.setText('-')
        self.result_size.setText('-')
        self.result_time.setText('-')
        self.result_command.clear()

        # 创建工作线程
        self.worker_thread = QThread(self)
        self.worker = BuildWorker(cfg)
        self.worker.moveToThread(self.worker_thread)

        # 连接信号
        self.worker_thread.started.connect(self.worker.run)
        self.worker.log.connect(self.result_log.append_line)
        self.worker.stage.connect(self._on_stage)
        self.worker.finished.connect(self._on_finished)

        # 清理连接
        self.worker.finished.connect(self.worker_thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker_thread.finished.connect(self.worker_thread.deleteLater)

        # 更新按钮状态
        self.build_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)

        # 启动线程
        self.worker_thread.start()

    def _cancel_build(self):
        """取消打包"""
        if self.worker:
            self.worker.cancel()
            self.result_log.append_line('已请求取消任务...')

    def _on_stage(self, text: str, value: int):
        """
        更新进度条阶段。
        当 value 在 20~90 之间时使用跑马灯（忙碌）模式，
        其他阶段显示具体百分比。
        """
        self.progress_label.setText(text)

        # 设置跑马灯模式
        if 20 <= value <= 90:
            self.progress.setRange(0, 0)  # 无限滚动
            self.update_progress_bar_pixel(value)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(value)

    def update_progress_bar_pixel(self, value):
        """像素化进度条效果，最终颜色为绿色"""
        green_value = int(value * 2.55)  # 计算绿色的色值
        self.progress.setStyleSheet(f"""
            QProgressBar::chunk {{
                background-color: rgba(0, {green_value}, 0, 0.8);  # 像素块逐渐变绿
                width: 10px;  # 模拟像素块
                border-radius: 1px;
                margin: 0px 1px;
            }}
        """)

    def _on_finished(self, success: bool, data: dict):
        """打包完成"""
        self.build_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)

        if success:
            artifact = data.get('artifact_path', '')  # 获取最终打包输出路径
            if artifact:
                # 确保路径指向实际生成的可执行文件或文件夹
                output_folder = os.path.dirname(artifact)
                self.result_status.setText('成功')
                self.result_artifact.setText(output_folder)  # 显示正确的文件夹路径
                self.result_size.setText(
                    f"{round(self._get_directory_size(output_folder) / (1024 * 1024), 2)} MB")  # 显示实际文件夹大小
                self.result_time.setText(f"{data.get('seconds', 0)} s")
                self.result_command.setPlainText(data.get('command', ''))
                self.result_log.success('打包完成')
            else:
                self.result_log.error("无法获取有效的输出路径")
        else:
            self._show_build_failure(
                data.get('errors', ['Unknown failure']),
                data.get('log', '')
            )

    @staticmethod
    def _get_directory_size(directory: str) -> int:
        """计算文件夹的总大小"""
        total_size = 0
        for dirpath, dirnames, filenames in os.walk(directory):
            for f in filenames:
                fp = os.path.join(dirpath, f)
                total_size += os.path.getsize(fp)
        return total_size

    def _show_build_failure(self, errors, log):
        """显示打包失败"""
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
        is_nuitka = (engine == 'nuitka')

        # Nuitka 独占选项
        self.standalone_check.setEnabled(is_nuitka)
        if not is_nuitka:
            self.standalone_check.setChecked(False)

        if hasattr(self, 'lto_check'):
            self.lto_check.setEnabled(is_nuitka)
            if not is_nuitka:
                self.lto_check.setChecked(False)

        # 切换到 Nuitka 时立即校验
        if is_nuitka:
            self._check_nuitka_environment_on_switch()

    def _check_nuitka_environment_on_switch(self):
        """用户切换到 Nuitka 时，做一次提示型校验"""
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
            QMessageBox.warning(
                self,
                'Nuitka 环境检查',
                message
            )

    def _check_nuitka_environment_before_build(self, cfg) -> bool:
        """开始打包前做一次阻断型校验，失败则不允许继续"""
        if not getattr(self, 'env_service', None):
            QMessageBox.warning(
                self,
                '运行环境检查',
                '环境服务未初始化，无法检查 Nuitka 编译器环境。'
            )
            return False

        ok, message = self.env_service.validate_nuitka_compiler_environment(
            cfg.python_path,
            cfg.target_platform,
            getattr(cfg, 'compiler', None),
        )

        if not ok:
            QMessageBox.warning(
                self,
                '运行环境检查',
                message
            )
            return False

        return True


def run():
    """运行应用程序"""
    app = QApplication([])
    app.setStyleSheet(THEME)
    window = MainWindow()
    window.show()
    app.exec()
