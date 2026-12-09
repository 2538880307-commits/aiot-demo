"""作业前/作业后工具核对对话框：拍摄（选择）图片 → NPU 识别 → 对照任务工具。"""
from datetime import datetime

from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QBrush, QColor, QImage, QPixmap
from PyQt5.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QHeaderView,
    QLabel, QPushButton, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from config import CONFIG
from services.detector import DetectionResult, ToolDetector
from services.mqtt_client import MqttPublisher
from services import tool_compare
from ui.workers import FunctionWorker

CONF_COLOR = {
    'ok': '#34d399',
    'missing': '#f87171',
    'short': '#f87171',
    'extra': '#fbbf24',
    'unsupported': '#94a3b8',
}


class PreviewLabel(QLabel):
    def __init__(self, placeholder: str, parent=None):
        super().__init__(placeholder, parent)
        self.setObjectName('Preview')
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(380, 300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._pixmap = None

    def set_image(self, image):
        if isinstance(image, QPixmap):
            self._pixmap = image
        else:  # numpy RGB
            height, width, _ = image.shape
            qimage = QImage(image.data, width, height, width * 3, QImage.Format_RGB888).copy()
            self._pixmap = QPixmap.fromImage(qimage)
        self._refresh()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self):
        if self._pixmap is None or self._pixmap.isNull():
            return
        target = self.size() - QSize(16, 16)
        if target.width() <= 0 or target.height() <= 0:
            return
        self.setPixmap(self._pixmap.scaled(target, Qt.KeepAspectRatio, Qt.SmoothTransformation))


class ToolCheckDialog(QDialog):
    """stage: pre（作业前）/ post（作业后）。"""

    def __init__(self, task: dict, stage: str, detector: ToolDetector, publisher: MqttPublisher,
                 user: dict, before_record: dict = None, parent=None):
        super().__init__(parent)
        self.task = task
        self.stage = stage
        self.detector = detector
        self.publisher = publisher
        self.user = user
        self.before_record = before_record or {}
        self.image_path = ''
        self.record = None
        self._worker = None
        self._build_ui()

    # ---------------- 界面 ----------------
    def _build_ui(self):
        is_pre = self.stage == 'pre'
        self.setWindowTitle('作业前工具核对' if is_pre else '作业后工具核对')
        self.resize(980, 720)
        self.setMinimumSize(880, 640)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        header = QVBoxLayout()
        header.setSpacing(4)
        title = QLabel('请拍摄作业前工具画面' if is_pre else '请拍摄作业后工具画面')
        title.setObjectName('DetailTitle')
        header.addWidget(title)
        sub = QLabel(
            f'任务：{self.task.get("title") or "未命名任务"}　·　'
            '当前设备未接入摄像头，请选择现场图片文件进行识别'
        )
        sub.setObjectName('CardHint')
        sub.setWordWrap(True)
        header.addWidget(sub)
        layout.addLayout(header)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        self.choose_button = QPushButton('选择图片并识别')
        self.choose_button.setObjectName('PrimaryButton')
        self.choose_button.clicked.connect(self._choose_image)
        toolbar.addWidget(self.choose_button)

        self.auto_publish = QCheckBox('识别后上报 MQTT')
        self.auto_publish.setChecked(True)
        toolbar.addWidget(self.auto_publish)

        self.path_label = QLabel('尚未选择图片')
        self.path_label.setObjectName('CardHint')
        self.path_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        toolbar.addWidget(self.path_label, 1)
        layout.addLayout(toolbar)

        content = QHBoxLayout()
        content.setSpacing(12)

        preview_panel = QFrame()
        preview_panel.setObjectName('Panel')
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(10, 10, 10, 10)
        preview_layout.setSpacing(6)
        preview_title = QLabel('现场画面')
        preview_title.setObjectName('PanelTitle')
        preview_layout.addWidget(preview_title)
        self.preview = PreviewLabel('选择图片后在此显示标注结果')
        preview_layout.addWidget(self.preview, 1)
        content.addWidget(preview_panel, 3)

        result_panel = QFrame()
        result_panel.setObjectName('Panel')
        result_layout = QVBoxLayout(result_panel)
        result_layout.setContentsMargins(10, 10, 10, 10)
        result_layout.setSpacing(6)

        self.total_label = QLabel('0')
        self.total_label.setObjectName('SummaryStrong')
        result_layout.addWidget(self.total_label)

        self.count_label = QLabel('尚未识别')
        self.count_label.setObjectName('Summary')
        self.count_label.setWordWrap(True)
        result_layout.addWidget(self.count_label)

        self.required_title = QLabel('与任务所需工具核对')
        self.required_title.setObjectName('PanelTitle')
        result_layout.addWidget(self.required_title)

        self.required_table = QTableWidget(0, 4)
        self.required_table.setHorizontalHeaderLabels(['工具', '要求数量', '识别数量', '结论'])
        self._init_table(self.required_table)
        result_layout.addWidget(self.required_table, 1)

        self.diff_title = QLabel('与作业前对比')
        self.diff_title.setObjectName('PanelTitle')
        self.diff_title.setVisible(self.stage == 'post')
        result_layout.addWidget(self.diff_title)

        self.diff_table = QTableWidget(0, 4)
        self.diff_table.setHorizontalHeaderLabels(['工具', '作业前', '作业后', '变化'])
        self._init_table(self.diff_table)
        self.diff_table.setVisible(self.stage == 'post')
        if self.stage == 'post':
            result_layout.addWidget(self.diff_table, 1)
            self._fill_before()

        content.addWidget(result_panel, 2)
        layout.addLayout(content, 1)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        self.status_label = QLabel('等待拍摄（选择图片）')
        self.status_label.setObjectName('StatusInfo')
        self.status_label.setWordWrap(True)
        footer.addWidget(self.status_label, 1)

        self.cancel_button = QPushButton('取消')
        self.cancel_button.clicked.connect(self.reject)
        footer.addWidget(self.cancel_button)

        self.confirm_button = QPushButton('确认并记录')
        self.confirm_button.setObjectName('PrimaryButton')
        self.confirm_button.setEnabled(False)
        self.confirm_button.clicked.connect(self._confirm)
        footer.addWidget(self.confirm_button)
        layout.addLayout(footer)

    @staticmethod
    def _init_table(table: QTableWidget):
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.NoSelection)
        table.setAlternatingRowColors(True)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for column in range(1, 4):
            table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeToContents)

    # ---------------- 识别 ----------------
    def _choose_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, '选择现场图片', '', '图片文件 (*.jpg *.jpeg *.png *.bmp)'
        )
        if not path:
            return
        self.image_path = path
        self.path_label.setText(path)
        pixmap = QPixmap(path)
        if not pixmap.isNull():
            self.preview.set_image(pixmap)
        self._start_detect()

    def _start_detect(self):
        if not self.image_path or (self._worker is not None and self._worker.isRunning()):
            return

        self.choose_button.setEnabled(False)
        self.confirm_button.setEnabled(False)
        self._set_status('正在 RK3588 NPU 上识别，请稍候…', 'info')

        image_path = self.image_path
        auto_publish = self.auto_publish.isChecked()
        stage = self.stage
        task = self.task

        def job():
            result = self.detector.detect(image_path)
            required_rows = tool_compare.compare_required(task.get('tools_required') or [], result.counts)
            diff_rows = None
            if stage == 'post':
                before_counts = (self.before_record or {}).get('counts') or {}
                diff_rows = tool_compare.compare_snapshots(before_counts, result.counts)

            published = False
            if auto_publish:
                published = self.publisher.publish_detection(
                    self.user.get('username', ''),
                    image_path.rsplit('/', 1)[-1],
                    result.items,
                    task={
                        'id': task.get('id'),
                        'title': task.get('title'),
                        'stage': stage,
                        'required': task.get('tools_required') or [],
                        'required_check': required_rows,
                        'before_after': diff_rows,
                    },
                )
            return {
                'result': result,
                'required_rows': required_rows,
                'diff_rows': diff_rows,
                'published': published,
            }

        worker = FunctionWorker(job, self)
        worker.succeeded.connect(self._on_detected)
        worker.failed.connect(self._on_failed)
        worker.finished.connect(self._on_finished)
        self._worker = worker
        worker.start()

    def _on_finished(self):
        self.choose_button.setEnabled(True)

    def _on_failed(self, message: str):
        self._set_status(f'识别失败：{message}', 'error')

    def _on_detected(self, payload: dict):
        result: DetectionResult = payload['result']
        required_rows = payload['required_rows']
        diff_rows = payload['diff_rows']

        self.preview.set_image(result.annotated)
        self.total_label.setText(f'识别 {len(result.items)} 件')
        if result.counts:
            parts = [f'{name} ×{count}' for name, count in sorted(result.counts.items(), key=lambda kv: (-kv[1], kv[0]))]
            self.count_label.setText('识别到：' + ' · '.join(parts))
        else:
            self.count_label.setText('未识别到工具，请调整图片后重新拍摄')

        self._fill_required(required_rows)
        if self.stage == 'post' and diff_rows is not None:
            self._fill_diff(diff_rows)

        self.required_title.setText('与任务所需工具核对：' + tool_compare.describe_required(required_rows))
        if self.stage == 'post':
            self.diff_title.setText('与作业前对比：' + tool_compare.describe_snapshots(diff_rows or []))

        self.record = {
            'stage': self.stage,
            'operator': self.user.get('username', ''),
            'timestamp': datetime.now().astimezone().isoformat(timespec='seconds'),
            'image': self.image_path.rsplit('/', 1)[-1],
            'image_path': self.image_path,
            'items': result.items,
            'counts': result.counts,
            'required_rows': required_rows,
            'diff_rows': diff_rows,
            'elapsed': round(result.elapsed, 2),
            'mqtt_ok': payload['published'],
        }

        if payload['published']:
            self._set_status(f'识别完成（{result.elapsed:.2f}s），结果已上报 {CONFIG.MQTT_TOPIC}', 'ok')
        elif self.auto_publish.isChecked():
            self._set_status(f'识别完成（{result.elapsed:.2f}s），但 MQTT 上报失败，请检查服务', 'error')
        else:
            self._set_status(f'识别完成（{result.elapsed:.2f}s），未上报 MQTT', 'info')
        self.confirm_button.setEnabled(True)

    def _fill_required(self, rows: list):
        self.required_table.setRowCount(len(rows))
        for row, item in enumerate(rows):
            detected = '—' if item['detected'] is None else str(item['detected'])
            cells = (
                QTableWidgetItem(item['label']),
                QTableWidgetItem(str(item['required'])),
                QTableWidgetItem(detected),
                QTableWidgetItem(tool_compare.STATUS_TEXT.get(item['status'], item['status'])),
            )
            for column in (1, 2, 3):
                cells[column].setTextAlignment(Qt.AlignCenter)
            color = CONF_COLOR.get(item['status'], '#94a3b8')
            cells[3].setForeground(QBrush(QColor(color)))
            for column, cell in enumerate(cells):
                self.required_table.setItem(row, column, cell)

    def _fill_diff(self, rows: list):
        self.diff_table.setRowCount(len(rows))
        for row, item in enumerate(rows):
            delta = item['after'] - item['before']
            if delta == 0:
                change, text, color = '—', '无变化', '#94a3b8'
            elif delta < 0:
                change, text, color = str(delta), f'缺失 {abs(delta)} 件', '#f87171'
            else:
                change, text, color = f'+{delta}', f'多出 {delta} 件', '#fbbf24'
            cells = (
                QTableWidgetItem(item['label']),
                QTableWidgetItem(str(item['before'])),
                QTableWidgetItem(str(item['after'])),
                QTableWidgetItem(text),
            )
            for column in (1, 2, 3):
                cells[column].setTextAlignment(Qt.AlignCenter)
            cells[3].setForeground(QBrush(QColor(color)))
            for column, cell in enumerate(cells):
                self.diff_table.setItem(row, column, cell)

    def _fill_before(self):
        before = (self.before_record or {}).get('counts') or {}
        rows = [{'label': name, 'before': count, 'after': 0, 'status': 'ok'}
                for name, count in sorted(before.items())]
        self.diff_table.setRowCount(len(rows))
        for row, item in enumerate(rows):
            cells = (
                QTableWidgetItem(item['label']),
                QTableWidgetItem(str(item['before'])),
                QTableWidgetItem('待识别'),
                QTableWidgetItem('—'),
            )
            for column in (1, 2, 3):
                cells[column].setTextAlignment(Qt.AlignCenter)
            for column, cell in enumerate(cells):
                self.diff_table.setItem(row, column, cell)

    def _confirm(self):
        if self.record is None:
            return
        self.accept()

    def _set_status(self, message: str, level: str):
        name = {'ok': 'StatusOk', 'error': 'StatusError'}.get(level, 'StatusInfo')
        self.status_label.setObjectName(name)
        self.status_label.setText(message)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

    def closeEvent(self, event):
        if self._worker is not None and self._worker.isRunning():
            self._worker.wait(3000)
        super().closeEvent(event)
