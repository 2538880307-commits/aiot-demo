"""边缘端运行配置（全部可用环境变量覆盖）。"""
import os
from pathlib import Path

EDGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = EDGE_DIR.parent


def _env(name: str, default: str) -> str:
    value = os.environ.get(name, '').strip()
    return value or default


class Config:
    # 主系统（运行在 Mac 上）
    BASE_URL = _env('EDGE_BASE_URL', 'http://192.168.1.8:8000').rstrip('/')
    REQUEST_TIMEOUT = float(_env('EDGE_REQUEST_TIMEOUT', '10'))

    # MQTT（EMQX）
    MQTT_HOST = _env('EDGE_MQTT_HOST', '192.168.1.8')
    MQTT_PORT = int(_env('EDGE_MQTT_PORT', '1883'))
    MQTT_TOPIC = _env('EDGE_MQTT_TOPIC', 'rail/line1/siteA/detect')
    MQTT_SITE = _env('EDGE_MQTT_SITE', 'line1/siteA')
    MQTT_CLIENT_ID = _env('EDGE_MQTT_CLIENT_ID', 'edge-rk3588')

    # 本地 RKNN 模型
    MODEL_PATH = _env(
        'EDGE_MODEL_PATH',
        str(PROJECT_ROOT / 'rk_windows' / 'best_tools.rknn'),
    )
    IMG_SIZE = 640
    CONF_THRESHOLD = float(_env('EDGE_CONF_THRESHOLD', '0.45'))
    NMS_THRESHOLD = float(_env('EDGE_NMS_THRESHOLD', '0.5'))

    APP_TITLE = '轨道交通检修工具监测平台 · 边缘端'


CONFIG = Config()
