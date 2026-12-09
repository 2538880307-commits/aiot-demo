"""MQTT 结果发布（EMQX）。"""
import json
import logging
import threading
from datetime import datetime

import paho.mqtt.client as mqtt

from config import CONFIG

LOGGER = logging.getLogger('edge.mqtt')


class MqttPublisher:
    def __init__(self, host: str = None, port: int = None, topic: str = None):
        self.host = host or CONFIG.MQTT_HOST
        self.port = port or CONFIG.MQTT_PORT
        self.topic = topic or CONFIG.MQTT_TOPIC
        self._lock = threading.Lock()
        self._client = mqtt.Client(
            client_id=f'{CONFIG.MQTT_CLIENT_ID}-{datetime.now().strftime("%H%M%S")}',
            clean_session=True,
        )
        self._connected = False
        self._connect_event = threading.Event()
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect

    def _on_connect(self, client, userdata, flags, rc, properties=None):
        self._connected = rc == 0
        if not self._connected:
            LOGGER.warning('MQTT 连接失败，返回码 %s', rc)
        self._connect_event.set()

    def _on_disconnect(self, client, userdata, rc, properties=None):
        self._connected = False

    def connect(self) -> bool:
        with self._lock:
            if self._connected:
                return True
            self._connect_event.clear()
            try:
                self._client.connect(self.host, self.port, keepalive=30)
                self._client.loop_start()
                self._connect_event.wait(2.0)
            except Exception as exc:  # noqa: BLE001
                LOGGER.warning('MQTT 连接异常: %s', exc)
                self._connected = False
                return False
            return self._connected

    def publish_detection(self, username: str, image_name: str, items: list, task: dict = None) -> bool:
        counts = {}
        for item in items:
            counts[item['name']] = counts.get(item['name'], 0) + 1

        payload = {
            'type': 'tool_detection',
            'source': 'edge-rk3588',
            'site': CONFIG.MQTT_SITE,
            'operator': username,
            'image': image_name,
            'timestamp': datetime.now().astimezone().isoformat(timespec='seconds'),
            'total': len(items),
            'counts': counts,
            'detections': items,
        }
        if task:
            payload['task'] = task

        if not self.connect():
            LOGGER.warning('MQTT 未连接，跳过发布')
            return False

        with self._lock:
            info = self._client.publish(self.topic, json.dumps(payload, ensure_ascii=False), qos=0)

        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            LOGGER.warning('MQTT 发布失败，返回码 %s', info.rc)
            return False
        try:
            info.wait_for_publish(timeout=1.0)
        except Exception:  # noqa: BLE001
            pass
        return True

    def close(self):
        try:
            self._client.loop_stop()
            self._client.disconnect()
        except Exception:  # noqa: BLE001
            pass
