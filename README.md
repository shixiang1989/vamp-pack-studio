# 🦇 VampPack Studio

<div align="center">

[![Python Version](https://img.shields.io/badge/python-3.9%2B-blue)](https://python.org)
[![License](https://img.shields.io/badge/license-MIT-green)](/LICENSE)
[![Framework](https://img.shields.io/badge/framework-PySide6-purple)](https://pypi.org/project/PySide6/)

**VampPack Studio** 是一个强大而优雅的 Python 项目打包 GUI 工具，致力于将复杂的 PyInstaller 和 Nuitka 命令行操作转化为简洁直观的图形界面配置。

![avatar.jpg](app%2Fresource%2Fimages%2Favatar.jpg)

- 原作者：**RootK1tana**
- 当前版本：**V3**

</div>

## ✨ 核心功能

- **🎛️ 双引擎支持**：完美集成了 **PyInstaller** 和 **Nuitka** 两种主流打包引擎，兼顾易用性与性能。
- **🧩 图形化配置界面**：几乎所有的打包参数均可通过图形界面完成配置，告别枯燥的命令行。
  - 主窗口提供常用核心选项。
  - **多配置弹窗** (构建选项、程序签名等) 管理高级功能，支持多弹窗同时打开，方便对比配置。
- **💾 配置方案管理**：可将当前打包选项保存为独立的 `配置方案`，支持新建、保存、加载、删除，方便在不同项目或不同需求间快速切换。
- **📦 内置实用模板**：提供 `Simple Script` (简单脚本)、`GUI App` (图形界面应用)、`Debug Mode` (调试模式) 等开箱即用的配置模板。
- **🐍 智能 Python 环境检测**：
  - 自动发现系统、虚拟环境和 Conda 环境中的 Python 解释器。
  - 主动推荐当前项目目录下的解释器。
- **🔧 内置依赖与环境管理**：
  - **打包前自动安装**：可选择在打包前自动执行 `pip install -r requirements.txt`。
  - **一键环境修复**：通过环境检查对话框，可直接安装 `PyInstaller`、`Nuitka` 以及各平台主流 C 编译器 (MSVC, GCC, LLVM/Clang)。
- **✍️ 高级代码签名**：
  - 支持对打包后的 Windows 可执行文件 (`signtool`) 和 macOS 应用包 (`codesign`) 进行签名。
  - 支持 macOS 的 `notarytool` 公证流程，分发更安全。
- **🚀 异步打包与实时反馈**：
  - 打包过程在独立线程中执行，界面永不冻结，并支持随时取消任务。
  - 实时的、带进度条的阶段性反馈。
  - 打包完成后自动估算并展示产物大小。
- **🚨 智能错误分析**：打包失败时，会根据输出日志自动分析常见错误原因 (如缺少依赖、编译器没找到等)，并给出解决建议。
- **📋 命令导出**：可将当前配置转换并展示为等效的完整命令行，方便学习或二次脚本化。
- **✨ 暗黑吸血鬼主题**：内置精心设计的深色 UI 主题 `Vampire Theme`，美观护眼，长时间使用更舒适。

## 🖥️ 用户界面预览

![VampPack Studio.png](app%2Fresource%2Fimages%2FVampPack%20Studio.png)

1.  **项目与打包模式配置区**：位于主窗口上方，集中管理项目路径、Python 环境、打包引擎和核心选项。
2.  **方案管理与操作区**：左侧为保存的配置方案列表，右侧为"打包结果"展示区，包含实时日志、生成命令和输出产物信息。
3.  **功能菜单栏**：提供对 `构建选项`、`程序签名`、`环境检查`、`应用设置`、`使用帮助` 等独立配置弹窗的访问入口。

