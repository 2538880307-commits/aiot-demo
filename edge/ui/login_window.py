"""员工登录界面：账号校验走主系统登录接口。"""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from config import CONFIG
from services.api_client import ApiClient
from ui.workers import FunctionWorker


class LoginWindow(QWidget):
    login_succeeded = pyqtSignal(object)

    def __init__(self, client: ApiClient, parent=None):
        super().__init__(parent)
        self.client = client
        self._worker = None
        self.setObjectName('LoginRoot')
        self.setWindowTitle(CONFIG.APP_TITLE)
        self.setFixedSize(960, 620)
        self._build_ui()

    # ---------------- 界面 ----------------
    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(36, 32, 36, 32)
        root.setSpacing(32)

        root.addWidget(self._build_brand(), 1)
        root.addWidget(self._build_card(), 0)

    def _build_brand(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName('BrandPanel')
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(32, 30, 32, 26)
        layout.setSpacing(14)

        badge = QLabel('EDGE NODE  ·  RK3588')
        badge.setObjectName('BrandBadge')
        badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        layout.addWidget(badge)

        title = QLabel('轨交工具\n智控台')
        title.setObjectName('BrandTitle')
        layout.addWidget(title)

        subtitle = QLabel('边缘端工作台 · 与主系统账号、任务实时同步')
        subtitle.setObjectName('BrandSub')
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        layout.addSpacing(16)
        for text in (
            '●  云端下发检修任务，本地领取后开始作业',
            '●  作业前 / 作业后拍摄识别，自动比对工具',
            '●  识别结果实时上报 MQTT，缺失多出一目了然',
        ):
            item = QLabel(text)
            item.setObjectName('BrandItem')
            item.setWordWrap(True)
            layout.addWidget(item)

        layout.addStretch(1)

        server = QLabel(f'主系统服务：{CONFIG.BASE_URL}\nMQTT 上报：{CONFIG.MQTT_HOST}:{CONFIG.MQTT_PORT}')
        server.setObjectName('BrandSub')
        layout.addWidget(server)
        return panel

    def _build_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName('LoginCard')
        card.setFixedWidth(372)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 34, 32, 28)
        layout.setSpacing(10)

        title = QLabel('员工登录')
        title.setObjectName('CardTitle')
        layout.addWidget(title)

        hint = QLabel('请使用主系统分配的工号账号登录')
        hint.setObjectName('CardHint')
        layout.addWidget(hint)
        layout.addSpacing(18)

        layout.addWidget(self._field_label('账号'))
        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText('请输入账号，例如 operator')
        self.username_edit.setClearButtonEnabled(True)
        layout.addWidget(self.username_edit)

        layout.addSpacing(6)
        layout.addWidget(self._field_label('密码'))
        self.password_edit = QLineEdit()
        self.password_edit.setPlaceholderText('请输入密码')
        self.password_edit.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.password_edit)

        layout.addSpacing(10)
        self.status_label = QLabel('')
        self.status_label.setObjectName('StatusError')
        self.status_label.setWordWrap(True)
        self.status_label.setMinimumHeight(20)
        layout.addWidget(self.status_label)

        self.login_button = QPushButton('登 录')
        self.login_button.setObjectName('PrimaryButton')
        self.login_button.setCursor(Qt.PointingHandCursor)
        self.login_button.setMinimumHeight(42)
        self.login_button.clicked.connect(self._on_login)
        layout.addWidget(self.login_button)

        layout.addStretch(1)
        footer = QLabel('登录信息与主系统一致 · 账号由管理员统一维护')
        footer.setObjectName('CardHint')
        footer.setAlignment(Qt.AlignCenter)
        layout.addWidget(footer)

        self.password_edit.returnPressed.connect(self._on_login)
        self.username_edit.returnPressed.connect(self.password_edit.setFocus)
        return card

    @staticmethod
    def _field_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName('FieldLabel')
        return label

    # ---------------- 逻辑 ----------------
    def _set_busy(self, busy: bool):
        self.login_button.setEnabled(not busy)
        self.login_button.setText('正在验证…' if busy else '登 录')
        self.username_edit.setEnabled(not busy)
        self.password_edit.setEnabled(not busy)

    def _show_error(self, message: str):
        self.status_label.setObjectName('StatusError')
        self.status_label.setText(message)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

    def _on_login(self):
        if self._worker is not None and self._worker.isRunning():
            return

        username = self.username_edit.text().strip()
        password = self.password_edit.text()
        if not username or not password:
            self._show_error('请输入账号和密码')
            return

        self.status_label.setText('')
        self._set_busy(True)

        worker = FunctionWorker(lambda: self.client.login(username, password), self)
        worker.succeeded.connect(self._on_login_success)
        worker.failed.connect(self._on_login_failed)
        worker.finished.connect(lambda: self._set_busy(False))
        self._worker = worker
        worker.start()

    def _on_login_success(self, user: dict):
        self._set_busy(False)
        self.status_label.setText('')
        self.login_succeeded.emit(user)

    def _on_login_failed(self, message: str):
        self._set_busy(False)
        self._show_error(message)
        self.password_edit.selectAll()
        self.password_edit.setFocus()

    def closeEvent(self, event):
        if self._worker is not None and self._worker.isRunning():
            self._worker.wait(3000)
        super().closeEvent(event)
