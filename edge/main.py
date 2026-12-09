"""边缘端桌面应用入口：员工登录 → 按权限进入工作台。"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PyQt5.QtWidgets import QApplication

from config import CONFIG
from services.api_client import ApiClient
from services.detector import ToolDetector
from services.mqtt_client import MqttPublisher
from ui.login_window import LoginWindow
from ui.main_window import MainWindow
from ui.theme import QSS


def main() -> int:
    # opencv-python 导入后会把 Qt 插件路径指向自身的精简目录，导致 PyQt5 无法加载 xcb，这里恢复系统插件。
    os.environ.pop('QT_QPA_PLATFORM_PLUGIN_PATH', None)

    app = QApplication(sys.argv)
    app.setApplicationName('AIoT Edge')
    app.setStyleSheet(QSS)

    client = ApiClient()
    detector = ToolDetector()
    publisher = MqttPublisher()
    windows = {}

    def open_login():
        login = LoginWindow(client)
        windows['login'] = login
        login.login_succeeded.connect(open_main)
        login.show()

    def open_main(user: dict):
        main_window = MainWindow(client, detector, publisher, user)
        windows['main'] = main_window
        main_window.logout_requested.connect(open_login)
        main_window.show()

        login = windows.pop('login', None)
        if login is not None:
            login.close()

    open_login()
    code = app.exec_()

    detector.release()
    publisher.close()
    return code


if __name__ == '__main__':
    print(f'{CONFIG.APP_TITLE} · 主系统 {CONFIG.BASE_URL}')
    sys.exit(main())
