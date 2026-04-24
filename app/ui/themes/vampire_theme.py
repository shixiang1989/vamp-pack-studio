THEME = """
QWidget { 
    background: #121018; 
    color: #ede7f6; 
    font-size: 13px; 
}

/* 组框样式 */
QGroupBox { 
    border: 1px solid #352947; 
    border-radius: 10px; 
    margin-top: 8px; 
    padding: 10px; 
    background: #181320; 
}
QGroupBox::title { 
    subcontrol-origin: margin; 
    left: 10px; 
    padding: 0 6px; 
    color: #cdb4ff; 
}

/* QFrame 保留边框 */
QFrame { 
    border: 1px solid #352947; 
    border-radius: 10px; 
}

/* 标签 - 全局无边框 */
QLabel { 
    border: none; 
    background-color: transparent; 
    padding: 2px 0px;
    margin: 0px;
}

/* 表单布局间距 */
QFormLayout {
    spacing: 12px;
}

/* 单行输入控件 - 限制高度 */
QLineEdit { 
    background: #21192b; 
    border: 1px solid #43305f; 
    border-radius: 8px; 
    padding: 6px 8px; 
    min-height: 16px;
    max-height: 16px;
}

/* 多行文本编辑器 - 不限制高度（让布局自行分配） */
QPlainTextEdit, QTextEdit { 
    background: #21192b; 
    border: 1px solid #43305f; 
    border-radius: 8px; 
    padding: 6px 8px; 
    /* 不设置 min-height / max-height，让 stretch 控制 */
}

/* 列表控件 - 不限制高度 */
QListWidget { 
    background: #21192b; 
    border: 1px solid #43305f; 
    border-radius: 8px; 
    padding: 6px 8px; 
    /* 不设置 min-height / max-height */
}

/* 下拉框 - 限制高度 */
QComboBox { 
    background: #21192b; 
    border: 1px solid #43305f; 
    border-radius: 8px; 
    padding: 6px 8px; 
    min-height: 16px;
    max-height: 16px;
}
QComboBox QAbstractItemView {
    background: #21192b;
    border: 1px solid #43305f;
    selection-background-color: #6f2dbd;
}

/* 按钮 - 限制高度 */
QPushButton { 
    background: #6f2dbd; 
    border: 0; 
    border-radius: 8px; 
    padding: 6px 12px; 
    min-height: 16px;
    max-height: 16px;
}
QPushButton:hover { 
    background: #8a3ffc; 
}
QPushButton:pressed { 
    background: #5a259a; 
}
QPushButton:disabled { 
    background: #3c3150; 
    color: #888; 
}

/* 复选框 */
QCheckBox {
    spacing: 6px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #43305f;
    background: #21192b;
}
QCheckBox::indicator:checked {
    background: #6f2dbd;
    border-color: #6f2dbd;
}

/* 标签页 */
QTabWidget::pane { 
    border: 1px solid #352947; 
}
QTabBar::tab { 
    background: #1a1522; 
    padding: 8px 12px; 
    margin-right: 2px; 
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}
QTabBar::tab:selected { 
    background: #2a1f37; 
    color: #ffffff; 
}

/* 滚动条 */
QScrollBar:vertical {
    background: #181320;
    width: 10px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #43305f;
    border-radius: 5px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: #6f2dbd;
}

/* 进度条 */
QProgressBar {
    background: #21192b;
    border: 1px solid #43305f;
    border-radius: 8px;
    text-align: center;
    color: #ede7f6;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #6f2dbd, stop:1 #8a3ffc);
    border-radius: 7px;
}

/* 水平分割线 */
QFrame#horizontalSeparator {
    background-color: #3c3c3c;
    max-height: 1px;
    min-height: 1px;
    margin: 4px 0px;
}
"""