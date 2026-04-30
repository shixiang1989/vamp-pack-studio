from PySide6.QtWidgets import QPlainTextEdit
class LogPanel(QPlainTextEdit):
    def __init__(self):
        super().__init__()
        self.setReadOnly(True)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    def append_line(self, text: str) -> None:
        self.appendPlainText(text)
    def info(self, text: str) -> None:
        self.append_line(f'[INFO] {text}')
    def success(self, text: str) -> None:
        self.append_line(f'[SUCCESS] {text}')
    def error(self, text: str) -> None:
        self.append_line(f'[ERROR] {text}')
