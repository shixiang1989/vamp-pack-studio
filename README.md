# VampPack Studio V3

VampPack Studio is a desktop UI for packaging Python projects with PyInstaller or Nuitka.

## What changed in V3
- Responsive UI refactor with resizable splitter and scrollable side panels
- Profile sidebar for one-project-many-config workflows
- Build result panel instead of success-only popups
- Settings page for defaults
- Environment status and one-click installer actions for packagers
- Stronger validation and more useful error analysis

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Windows activation:

```powershell
.venv\Scripts\activate
```

## Dependency model
- The app itself does **not** need PyInstaller and Nuitka installed globally.
- The selected Python environment for a project should contain the packager you want to use:
  - `pip install pyinstaller`
  - `pip install nuitka`
- Nuitka also needs a C compiler/toolchain:
  - Windows: Visual Studio Build Tools (MSVC) or MinGW where appropriate
  - macOS: Xcode Command Line Tools (`xcode-select --install`)
- V3 includes environment checks and install buttons for PyInstaller/Nuitka, but it does not auto-install full compiler toolchains.

## Product direction
This version is intended to be close to a releasable internal tool, while still remaining source-first and extensible.
