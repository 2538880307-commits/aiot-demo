"""界面样式：对齐云端前端的深蓝侧边栏 + 浅色内容区风格。"""

QSS = """
* {
    font-family: "Noto Sans CJK SC", "WenQuanYi Zen Hei", "Noto Sans CJK TC", sans-serif;
    font-size: 14px;
    color: #0f172a;
}
QWidget#LoginRoot, QWidget#MainRoot {
    background: #eef2f5;
}
QFrame#BrandPanel {
    background: #102a3f;
    border-radius: 16px;
}
QLabel#BrandBadge {
    color: #7dd3c0;
    background: rgba(13, 148, 136, 0.18);
    border: 1px solid #2f6b63;
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 11px;
}
QLabel#BrandTitle {
    font-size: 30px;
    font-weight: 700;
    color: #ffffff;
}
QLabel#BrandSub {
    font-size: 13px;
    color: #a9c1d4;
}
QLabel#BrandItem {
    font-size: 13px;
    color: #cfe0ea;
    padding-left: 2px;
}
QFrame#LoginCard {
    background: #ffffff;
    border: 1px solid #e5edf2;
    border-radius: 16px;
}
QLabel#CardTitle {
    font-size: 22px;
    font-weight: 700;
    color: #0f172a;
}
QLabel#CardHint {
    font-size: 12px;
    color: #8aa0b2;
}
QLabel#FieldLabel {
    font-size: 12px;
    color: #475569;
}
QLineEdit {
    background: #ffffff;
    border: 1px solid #dbe5ec;
    border-radius: 8px;
    padding: 10px 12px;
    font-size: 14px;
    color: #0f172a;
    selection-background-color: #0f766e;
    selection-color: #ffffff;
}
QLineEdit:focus {
    border: 1px solid #0f766e;
}
QPushButton#PrimaryButton {
    background: #0f766e;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 10px 18px;
    font-size: 15px;
    font-weight: 600;
}
QPushButton#PrimaryButton:hover {
    background: #0d9488;
}
QPushButton#PrimaryButton:pressed {
    background: #115e59;
}
QPushButton#PrimaryButton:disabled {
    background: #dbe5ea;
    color: #94a3b8;
}
QPushButton {
    background: #ffffff;
    border: 1px solid #d6e2e9;
    border-radius: 8px;
    padding: 8px 16px;
    color: #334155;
    font-size: 13px;
}
QPushButton:hover {
    border-color: #0f766e;
    color: #0f766e;
}
QPushButton:pressed {
    background: #f1f5f8;
}
QPushButton:disabled {
    color: #a9b8c4;
    border-color: #e6edf2;
    background: #f8fafb;
}
QLabel#StatusInfo { color: #0284c7; font-size: 13px; }
QLabel#StatusError { color: #dc2626; font-size: 13px; }
QLabel#StatusOk { color: #0f766e; font-size: 13px; }

/* ---------------- 顶部信息栏 ---------------- */
QFrame#HeaderCard {
    background: #ffffff;
    border: 1px solid #e5edf2;
    border-radius: 14px;
}
QLabel#HeaderTitle {
    font-size: 24px;
    font-weight: 700;
    color: #0f172a;
}
QFrame#InfoChip {
    background: #f4f8f9;
    border: 1px solid #e3ecef;
    border-radius: 10px;
}
QLabel#InfoLabel {
    color: #8aa0b2;
    font-size: 11px;
}
QLabel#InfoValue {
    color: #0f172a;
    font-size: 14px;
    font-weight: 600;
}
QPushButton#LogoutButton {
    background: #ffffff;
    border: 1px solid #fca5a5;
    border-radius: 9px;
    color: #dc2626;
    padding: 8px 16px;
    font-size: 13px;
}
QPushButton#LogoutButton:hover {
    background: #fef2f2;
    border-color: #f87171;
}

/* ---------------- 内容卡片 ---------------- */
QFrame#PageCard {
    background: #ffffff;
    border: 1px solid #e5edf2;
    border-radius: 14px;
}
QFrame#Panel {
    background: #ffffff;
    border: 1px solid #e6edf2;
    border-radius: 10px;
}
QFrame#DetailPane {
    background: #f8fafb;
    border: 1px solid #e6edf2;
    border-radius: 10px;
}
QLabel#PanelTitle {
    font-size: 13px;
    font-weight: 600;
    color: #475569;
}
QLabel#SectionTitle {
    font-size: 16px;
    font-weight: 700;
    color: #0f172a;
}
QLabel#DetailTitle {
    font-size: 20px;
    font-weight: 700;
    color: #0f172a;
}
QLabel#Summary {
    font-size: 13px;
    color: #475569;
}
QLabel#SummaryStrong {
    font-size: 20px;
    font-weight: 700;
    color: #0f766e;
}
QLabel#Preview {
    background: #f1f5f8;
    border: 1px dashed #cfdde5;
    border-radius: 10px;
    color: #8aa0b2;
    font-size: 13px;
}
QLabel#RecordBox {
    background: #f2f8f7;
    border: 1px solid #d7ece7;
    border-radius: 10px;
    padding: 12px;
    color: #3f5b57;
    font-size: 13px;
}

/* ---------------- 任务卡片列表 ---------------- */
QListWidget#TaskList {
    background: transparent;
    border: none;
    padding: 0;
}
QListWidget#TaskList::item {
    background: transparent;
    border: none;
    margin-bottom: 10px;
}
QWidget#TaskCard {
    background: #ffffff;
    border: 1px solid #e2eaf0;
    border-radius: 10px;
}
QWidget#TaskCard[selected="true"] {
    background: #eef7f5;
    border: 1px solid #0f766e;
}
QLabel#TaskCardTitle {
    font-size: 14px;
    font-weight: 600;
    color: #0f172a;
    background: transparent;
}
QLabel#TaskCardMeta {
    font-size: 11px;
    color: #8aa0b2;
    background: transparent;
}

/* ---------------- 表格 ---------------- */
QTableWidget {
    background: #ffffff;
    alternate-background-color: #fbfcfd;
    border: none;
    gridline-color: #eef3f6;
    selection-background-color: #e6f4f1;
    selection-color: #0f172a;
}
QTableWidget::item {
    padding: 6px;
    border-bottom: 1px solid #eef3f6;
}
QHeaderView::section {
    background: #f6f9fa;
    color: #64748b;
    border: none;
    border-bottom: 1px solid #e6edf2;
    padding: 8px 6px;
    font-size: 12px;
    font-weight: 600;
}
QTableCornerButton::section {
    background: #f6f9fa;
    border: none;
}

/* ---------------- 滚动条 ---------------- */
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #cbd5e1;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: transparent;
    height: 8px;
}
QScrollBar::handle:horizontal {
    background: #cbd5e1;
    border-radius: 4px;
    min-width: 30px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

QCheckBox {
    color: #475569;
    font-size: 12px;
    spacing: 6px;
}
QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid #b9cbd7;
    background: #ffffff;
}
QCheckBox::indicator:checked {
    background: #0f766e;
    border-color: #0f766e;
}
QMessageBox, QDialog {
    background: #eef2f5;
}
QToolTip {
    background: #0f172a;
    color: #ffffff;
    border: none;
    padding: 6px;
}
"""
