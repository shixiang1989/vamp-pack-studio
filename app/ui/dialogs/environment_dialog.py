from __future__ import annotations

import os
import platform

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import (
    QVBoxLayout, QTextEdit, QPushButton, QHBoxLayout,
    QDialogButtonBox, QMessageBox
)

from app.ui.dialogs.base_dialog import BaseConfigDialog


class EnvironmentDialog(BaseConfigDialog):
    def __init__(self, parent=None):
        super().__init__("运行环境检查", parent)
        self.env_service = None
        self._latest_report_text = ''
        self._latest_status_text = ''

        # 当前安装进程
        self._install_process = None
        self._install_title = ''

    def _set_installing(self, installing: bool):
        """安装过程中禁用相关按钮，避免重复点击"""
        self.install_pyinstaller_btn.setEnabled(not installing)
        self.install_nuitka_btn.setEnabled(not installing)
        self.install_msvc_btn.setEnabled(not installing)
        self.install_gcc_btn.setEnabled(not installing)
        self.install_llvm_btn.setEnabled(not installing)
        self.refresh_env_btn.setEnabled(not installing)

    def set_env_service(self, env_service):
        """设置环境服务"""
        self.env_service = env_service

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # 环境状态显示
        self.env_status_text = QTextEdit()
        self.env_status_text.setReadOnly(True)
        layout.addWidget(self.env_status_text, 1)

        # 第一行：Python 打包工具
        tools_layout = QHBoxLayout()

        self.install_pyinstaller_btn = QPushButton('安装 PyInstaller')
        self.install_pyinstaller_btn.clicked.connect(
            lambda: self._install_python_package('pyinstaller')
        )

        self.install_nuitka_btn = QPushButton('安装 Nuitka')
        self.install_nuitka_btn.clicked.connect(
            lambda: self._install_python_package('nuitka')
        )

        tools_layout.addWidget(self.install_pyinstaller_btn)
        tools_layout.addWidget(self.install_nuitka_btn)
        tools_layout.addStretch(1)

        layout.addLayout(tools_layout)

        # 第二行：编译器安装
        compiler_layout = QHBoxLayout()

        self.install_msvc_btn = QPushButton('安装 MSVC')
        self.install_msvc_btn.clicked.connect(self._install_msvc)

        self.install_gcc_btn = QPushButton('安装 GCC')
        self.install_gcc_btn.clicked.connect(self._install_gcc)

        self.install_llvm_btn = QPushButton('安装 LLVM')
        self.install_llvm_btn.clicked.connect(self._install_llvm)

        self.refresh_env_btn = QPushButton('刷新运行环境')
        self.refresh_env_btn.clicked.connect(self._refresh_environment)

        compiler_layout.addWidget(self.install_msvc_btn)
        compiler_layout.addWidget(self.install_gcc_btn)
        compiler_layout.addWidget(self.install_llvm_btn)
        compiler_layout.addWidget(self.refresh_env_btn)
        compiler_layout.addStretch(1)

        layout.addLayout(compiler_layout)

        # 对话框按钮
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _refresh_environment(self):
        """刷新环境状态：仅显示 Python / PyInstaller / Nuitka / Compiler 四项"""
        if not self.env_service:
            return

        python_path = ''
        target_platform = ''
        compiler = ''

        parent = self.parent()
        if parent is not None:
            try:
                python_path = self._get_current_python_path()
                if not python_path or not os.path.exists(python_path):
                    QMessageBox.warning(self, '安装依赖包', '请先选择有效的 Python 解释器！')
                    return

                target_platform = parent.target_combo.currentText().strip()
                compiler = getattr(parent.current_config, 'compiler', '')
            except Exception:
                pass

        if not python_path and self.config:
            python_path = getattr(self.config, 'python_path', '')
        if not target_platform and self.config:
            target_platform = getattr(self.config, 'target_platform', '')
        if not compiler and self.config:
            compiler = getattr(self.config, 'compiler', '')

        rows = self.env_service.environment_report(
            python_path,
            target_platform,
            compiler
        )

        wanted_order = ['Python', 'PyInstaller', 'Nuitka', 'Compiler']
        row_map = {}

        for name, state, detail in rows:
            if name in wanted_order:
                row_map[name] = (state, detail)

        lines = ['当前环境明细：']

        for name in wanted_order:
            if name not in row_map:
                continue

            state, detail = row_map[name]
            lines.append(f'{name}: {state}')
            lines.append(f'  {detail}')
            lines.append('')

        self._latest_report_text = '\n'.join(lines).rstrip()
        self._render_text()

    def _install_msvc(self):
        """安装 MSVC 编译器"""
        if platform.system() != 'Windows':
            QMessageBox.information(self, '安装 MSVC', 'MSVC 仅支持 Windows 系统。')
            return

        if not self._check_install_conditions('MSVC'):
            return

        # 异步安装（之前已经改成 QProcess 方案）
        self._start_install_command(
            '安装 MSVC',
            'choco install visualstudio2022buildtools -y'
        )

    def _install_gcc(self):
        """安装 GCC 编译器"""
        system_name = platform.system()

        if system_name == 'Windows':
            if not self._check_install_conditions('GCC'):
                return
            self._start_install_command('安装 GCC', 'choco install mingw -y')

        elif system_name == 'Darwin':
            if not self._check_install_conditions('GCC'):
                return
            self._start_install_command('安装 GCC', 'brew install gcc')

        else:
            QMessageBox.warning(
                self,
                '安装 GCC',
                '当前系统暂不支持自动安装 GCC，请手动安装。'
            )

    def _install_llvm(self):
        """安装 LLVM 编译器"""
        system_name = platform.system()

        if system_name == 'Windows':
            if not self._check_install_conditions('LLVM'):
                return
            self._start_install_command('安装 LLVM', 'choco install llvm -y')

        elif system_name == 'Darwin':
            if not self._check_install_conditions('LLVM'):
                return
            self._start_install_command('安装 LLVM', 'brew install llvm')

        else:
            QMessageBox.warning(
                self,
                '安装 LLVM',
                '当前系统暂不支持自动安装 LLVM，请手动安装。'
            )

    def set_status(self, status: str):
        """更新状态显示，不覆盖环境报告"""
        self._latest_status_text = status or ''
        self._render_text()

    def append_status(self, text: str):
        """追加状态输出"""
        text = (text or '').strip()
        if not text:
            return

        if self._latest_status_text.strip():
            self._latest_status_text += '\n' + text
        else:
            self._latest_status_text = text

        self._render_text()

    def _load_from_config(self):
        """从配置加载数据"""
        self._refresh_environment()

    def _collect_changes(self) -> dict:
        """环境对话框不修改配置，只检查状态"""
        return {}

    def _render_text(self):
        """统一渲染环境报告和状态信息"""
        parts = []

        if getattr(self, '_latest_report_text', '').strip():
            parts.append(self._latest_report_text.strip())

        if getattr(self, '_latest_status_text', '').strip():
            parts.append("=== 状态信息 ===\n" + self._latest_status_text.strip())

        self.env_status_text.setPlainText('\n\n'.join(parts).strip())

    def _get_current_python_path(self) -> str:
        """获取当前主界面实际选中的 Python 解释器路径"""
        python_path = ''

        parent = self.parent()
        if parent is not None:
            try:
                python_path = (
                        parent.python_combo.currentData() or
                        (parent.python_combo.currentText().split('|')[-1].strip()
                         if parent.python_combo.currentText() else '')
                )
            except Exception:
                python_path = ''

        if not python_path and self.config:
            python_path = (getattr(self.config, 'python_path', '') or '').strip()

        return python_path

    def _install_python_package(self, package_name: str):
        """异步安装 Python 包（PyInstaller / Nuitka）"""
        python_path = self._get_current_python_path()

        if not python_path or not os.path.exists(python_path):
            QMessageBox.warning(
                self,
                '安装依赖包',
                '请先选择有效的 Python 解释器！'
            )
            return

        title = f'安装 {package_name}'

        self._start_install_process(
            title,
            python_path,
            [
                '-m',
                'pip',
                'install',
                package_name,
            ]
        )

    def _start_install_process(
            self,
            title: str,
            program: str,
            arguments: list[str] | None = None,
    ):
        """异步启动安装进程，并实时显示安装输出"""
        if self._install_process is not None:
            QMessageBox.information(
                self,
                '安装任务',
                '当前已有安装任务正在运行，请等待完成后再操作。'
            )
            return

        arguments = arguments or []

        self._install_title = title
        self._latest_status_text = ''
        self.set_status(f'{title}：准备开始安装...')
        self.append_status(f'执行命令：{program} {" ".join(arguments)}')

        process = QProcess(self)
        process.setProgram(program)
        process.setArguments(arguments)

        # 合并标准输出和错误输出，方便统一显示
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)

        process.started.connect(self._on_install_started)
        process.readyReadStandardOutput.connect(self._on_install_output)
        process.finished.connect(self._on_install_finished)
        process.errorOccurred.connect(self._on_install_error)

        self._install_process = process
        self._set_installing(True)

        process.start()

    def _start_install_command(self, title: str, command: str):
        """
        异步启动 shell 命令。
        用于 choco / brew 这类外部命令。
        """
        if platform.system() == 'Windows':
            self._start_install_process(
                title,
                'cmd',
                ['/c', command]
            )
        else:
            self._start_install_process(
                title,
                '/bin/sh',
                ['-c', command]
            )

    def _on_install_started(self):
        """安装进程启动后提示"""
        self.append_status(f'{self._install_title}：安装进程已启动，正在执行...')

    def _on_install_output(self):
        """实时读取安装输出"""
        if not self._install_process:
            return

        data = self._install_process.readAllStandardOutput()
        text = bytes(data).decode(errors='replace').strip()

        if text:
            self.append_status(text)

    def _on_install_finished(self, exit_code: int, exit_status):
        """安装完成后处理"""
        title = self._install_title or '安装任务'

        if exit_code == 0:
            self.append_status(f'{title}：安装完成。')
            QMessageBox.information(self, title, f'{title}安装完成。')
        else:
            self.append_status(f'{title}：安装失败，退出码：{exit_code}')
            QMessageBox.warning(
                self,
                title,
                f'{title}安装失败，退出码：{exit_code}。\n\n请查看上方输出信息。'
            )

        self._install_process = None
        self._install_title = ''
        self._set_installing(False)

        # 安装完成后刷新环境信息
        self._refresh_environment()

    def _on_install_error(self, error):
        """安装进程启动或运行错误"""
        title = self._install_title or '安装任务'

        error_text = ''
        if self._install_process:
            error_text = self._install_process.errorString()

        self.append_status(f'{title}：安装进程异常：{error_text}')

        QMessageBox.warning(
            self,
            title,
            f'{title}安装进程异常：{error_text}'
        )

        self._install_process = None
        self._install_title = ''
        self._set_installing(False)

    def _is_admin(self) -> bool:
        """检测当前是否管理员权限"""
        system_name = platform.system()
        if system_name == 'Windows':
            try:
                return ctypes.windll.shell32.IsUserAnAdmin() != 0
            except Exception:
                return False
        else:  # macOS / Linux
            return os.geteuid() == 0

    def _check_package_manager(self) -> tuple[bool, str]:
        """检测系统包管理器是否存在"""
        system_name = platform.system()
        if system_name == 'Windows':
            if shutil.which('choco'):
                return True, 'Chocolatey 已安装'
            else:
                return False, 'Chocolatey 未安装，请先安装 Chocolatey'
        elif system_name == 'Darwin':
            if shutil.which('brew'):
                return True, 'Homebrew 已安装'
            else:
                return False, 'Homebrew 未安装，请先安装 Homebrew'
        else:
            return False, f'未知系统 {system_name}，无法自动安装'

    def _check_install_conditions(self, tool_name: str) -> bool:
        """
        在安装 MSVC/GCC/LLVM 前检查：
        1. 是否管理员
        2. 包管理器是否可用
        """
        if not self._is_admin():
            QMessageBox.warning(
                self,
                f'{tool_name} 安装',
                f'当前未以管理员权限运行，无法自动安装 {tool_name}。\n'
                '请以管理员身份重新运行软件，或手动安装。'
            )
            return False

        ok, msg = self._check_package_manager()
        if not ok:
            QMessageBox.warning(
                self,
                f'{tool_name} 安装',
                f'{tool_name} 安装前提未满足：\n{msg}\n'
                '请手动安装。'
            )
            return False

        return True