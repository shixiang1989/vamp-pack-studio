from __future__ import annotations
import platform

def current_platform() -> str:
    system = platform.system().lower()
    if system.startswith('win'):
        return 'windows'
    if system == 'darwin':
        return 'macos'
    return 'linux'

def arch_label() -> str:
    machine = platform.machine().lower()
    if 'arm' in machine or 'aarch64' in machine:
        return 'arm64'
    if machine in ('x86_64', 'amd64'):
        return 'x86_64'
    return 'default'

def path_sep_for_add_data() -> str:
    return ';' if current_platform() == 'windows' else ':'
