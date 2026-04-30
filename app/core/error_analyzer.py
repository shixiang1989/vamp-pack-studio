class ErrorAnalyzer:
    RULES = [
        ('missing dependency', ['ModuleNotFoundError', 'No module named'], 'Install the package in the selected Python environment or add it to hidden imports.'),
        ('missing compiler', ['cl.exe not found', 'gcc not found', 'clang not found', 'fatal error C1083'], 'Install the required compiler toolchain for Nuitka and retry.'),
        ('permission denied', ['Permission denied', 'Access is denied'], 'Change the output directory or run with sufficient permissions.'),
        ('icon issue', ['icon', 'icns', 'ico'], 'Check that the icon format matches the target platform.'),
        ('signing issue', ['codesign', 'signtool', 'not signed'], 'Verify signing configuration and installed signing tools.'),
    ]
    def analyze(self, full_log: str) -> tuple[str, str]:
        haystack = (full_log or '').lower()
        for label, needles, suggestion in self.RULES:
            if any(n.lower() in haystack for n in needles):
                return label, suggestion
        return 'unknown error', 'Review the command and logs, then retry with fewer advanced options.'
