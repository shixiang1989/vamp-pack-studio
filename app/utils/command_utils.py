from __future__ import annotations
import shlex
FORBIDDEN_TOKENS = {'&&', '|', ';', '>', '<', '>>', '2>', '2>&1'}

def split_custom_args(text: str) -> list[str]:
    if not text.strip():
        return []
    return shlex.split(text, posix=False)

def validate_custom_args(args: list[str]) -> list[str]:
    problems: list[str] = []
    for token in args:
        if token in FORBIDDEN_TOKENS:
            problems.append(f'Dangerous token not allowed: {token}')
    return problems

def render_command(args: list[str]) -> str:
    return ' '.join(shlex.quote(x) for x in args)
