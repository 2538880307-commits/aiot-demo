"""登录后的边缘端工作台：深蓝侧边栏 + 浅色内容区，展示云端下发的检修任务。"""
from datetime import datetime

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMainWindow, QPushButton, QSizePolicy, QSplitter, QVBoxLayout, QWidget,
)

from config import CONFIG
from services import tool_compare
from services.api_client import ApiClient
from services.detector import ToolDetector
from services.mqtt_client import MqttPublisher
from services.task_store import TaskRecordStore
from ui.task_dialog import ToolCheckDialog
from ui.workers import FunctionWorker

STATUS_TEXT = {
    'draft': '草稿',
    'assigned': '待领取',
    'accepted': '进行中',
    'completed': '已完成',
    'cancelled': '已取消',
}
STATUS_PILL = {
    'draft': ('#f1f5f9', '#64748b'),
    'assigned': ('#dbeafe', '#1d4ed8'),
    'accepted': ('#dbeafe', '#1d4ed8'),
    'completed': ('#dcfce7', '#16a34a'),
    'cancelled': ('#fee2e2', '#dc2626'),
}
VISIBLE_STATUS = ('assigned', 'accepted', 'completed')


def _fmt_time(value) -> str:
    if not value:
        return '—'
    try:
        return datetime.fromisoformat(value).strftime('%m-%d %H:%M')
    except (ValueError, TypeError):
        return str(value)


def format_tools(tools) -> str:
    if not tools:
        return '—'
    parts = []
    for tool in tools:
        if isinstance(tool, dict):
            name = tool.get('tool_name') or tool.get('name') or ''
            quantity = tool.get('quantity')
            parts.append(f'{name}×{quantity}' if name and quantity else str(name))
        else:
            parts.append(str(tool))
    return '、'.join(parts) or '—'


def apply_pill(label: QLabel, status: str, padding: str = '1px 10px'):
    bg, fg = STATUS_PILL.get(status, ('#f1f5f9', '#64748b'))
    label.setText(STATUS_TEXT.get(status, status or ''))
    label.setStyleSheet(
        f'background: {bg}; color: {fg}; border: none; border-radius: 10px;'
        f' padding: {padding}; font-size: 11px; font-weight: 600;'
    )


class TaskItemCard(QWidget):
    """任务列表中的卡片：标题 + 状态徽标 + 时间。"""

    def __init__(self, task: dict, parent=None):
        super().__init__(parent)
        self.setObjectName('TaskCard')
        self.setAttribute(Qt.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(6)

        title = QLabel(task.get('title') or '未命名任务')
        title.setObjectName('TaskCardTitle')
        layout.addWidget(title)

        row = QHBoxLayout()
        row.setSpacing(8)
        pill = QLabel()
        apply_pill(pill, task.get('status', ''))
        row.addWidget(pill)
        meta = QLabel(f'{_fmt_time(task.get("start_time"))} ~ {_fmt_time(task.get("end_time"))}')
        meta.setObjectName('TaskCardMeta')
        row.addWidget(meta, 1)
        layout.addLayout(row)

    def set_selected(self, selected: bool):
        self.setProperty('selected', 'true' if selected else 'false')
        self.style().unpolish(self)
        self.style().polish(self)


class TaskBoardPage(QWidget):
    def __init__(self, client: ApiClient, detector: ToolDetector, publisher: MqttPublisher,
                 user: dict, parent=None):
        super().__init__(parent)
        self.client = client
        self.detector = detector
        self.publisher = publisher
        self.user = user
        self.store = TaskRecordStore()
        self.tasks = []
        self._worker = None
        self._build_ui()
        self.refresh()

    # ---------------- 界面 ----------------
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        card = QFrame()
        card.setObjectName('PageCard')
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 12)
        layout.setSpacing(12)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        title = QLabel('我的检修任务')
        title.setObjectName('SectionTitle')
        toolbar.addWidget(title)

        self.hint_label = QLabel('仅显示云端已下发的任务，领取后即可开始作业')
        self.hint_label.setObjectName('CardHint')
        self.hint_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        toolbar.addWidget(self.hint_label, 1)

        self.refresh_button = QPushButton('刷新任务')
        self.refresh_button.clicked.connect(self.refresh)
        toolbar.addWidget(self.refresh_button)
        layout.addLayout(toolbar)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)

        self.task_list = QListWidget()
        self.task_list.setObjectName('TaskList')
        self.task_list.setMinimumWidth(280)
        self.task_list.setMaximumWidth(360)
        self.task_list.itemSelectionChanged.connect(self._on_selection_changed)
        splitter.addWidget(self.task_list)

        splitter.addWidget(self._build_detail())
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)

        self.status_label = QLabel('')
        self.status_label.setObjectName('StatusInfo')
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        root.addWidget(card)

    def _build_detail(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName('DetailPane')
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(8)

        self.detail_title = QLabel('请选择任务')
        self.detail_title.setObjectName('DetailTitle')
        self.detail_title.setWordWrap(True)
        layout.addWidget(self.detail_title)

        self.status_badge = QLabel('')
        self.status_badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        layout.addWidget(self.status_badge)

        self.meta_label = QLabel('')
        self.meta_label.setObjectName('Summary')
        self.meta_label.setWordWrap(True)
        layout.addWidget(self.meta_label)

        self.tools_label = QLabel('')
        self.tools_label.setObjectName('Summary')
        self.tools_label.setWordWrap(True)
        layout.addWidget(self.tools_label)

        self.desc_label = QLabel('')
        self.desc_label.setObjectName('CardHint')
        self.desc_label.setWordWrap(True)
        layout.addWidget(self.desc_label)

        steps = QLabel('作业流程：① 领取任务 → ② 开始作业 · 拍摄作业前工具 → ③ 完成作业 · 拍摄作业后工具')
        steps.setObjectName('CardHint')
        steps.setWordWrap(True)
        layout.addWidget(steps)

        self.record_box = QLabel('尚无识别记录')
        self.record_box.setObjectName('RecordBox')
        self.record_box.setWordWrap(True)
        self.record_box.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.record_box.setMinimumHeight(130)
        layout.addWidget(self.record_box, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch(1)

        self.accept_button = QPushButton('领取任务')
        self.accept_button.setObjectName('PrimaryButton')
        self.accept_button.clicked.connect(self._accept_task)
        buttons.addWidget(self.accept_button)

        self.start_button = QPushButton('开始作业')
        self.start_button.clicked.connect(self._start_work)
        buttons.addWidget(self.start_button)

        self.complete_button = QPushButton('完成作业')
        self.complete_button.clicked.connect(self._complete_work)
        buttons.addWidget(self.complete_button)
        layout.addLayout(buttons)
        return panel

    # ---------------- 数据 ----------------
    def refresh(self):
        if self._worker is not None and self._worker.isRunning():
            return
        self.refresh_button.setEnabled(False)
        self._set_status('正在同步云端任务…', 'info')

        username = self.user.get('username', '')
        worker = FunctionWorker(lambda: self.client.list_tasks(username), self)
        worker.succeeded.connect(self._on_tasks_loaded)
        worker.failed.connect(self._on_tasks_failed)
        worker.finished.connect(lambda: self.refresh_button.setEnabled(True))
        self._worker = worker
        worker.start()

    def _on_tasks_loaded(self, tasks: list):
        current = self._selected_task()
        keep_id = current.get('id') if current else None

        self.tasks = [task for task in tasks if task.get('status') in VISIBLE_STATUS]
        self.task_list.clear()
        for task in self.tasks:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, task)
            card = TaskItemCard(task)
            item.setSizeHint(card.sizeHint())
            item.setToolTip(format_tools(task.get('tools_required')))
            self.task_list.addItem(item)
            self.task_list.setItemWidget(item, card)

        target_row = 0
        if keep_id is not None:
            for row, task in enumerate(self.tasks):
                if task.get('id') == keep_id:
                    target_row = row
                    break
        if self.tasks:
            self.task_list.setCurrentRow(target_row)
            self._set_status(f'已同步 {len(self.tasks)} 条任务', 'ok')
        else:
            self._show_empty()
            self._set_status('当前没有云端下发的任务', 'info')

    def _on_tasks_failed(self, message: str):
        self._set_status(f'任务同步失败：{message}', 'error')

    def _selected_task(self):
        item = self.task_list.currentItem()
        if item is None:
            return None
        return item.data(Qt.UserRole)

    # ---------------- 详情 ----------------
    def _on_selection_changed(self):
        for row in range(self.task_list.count()):
            item = self.task_list.item(row)
            card = self.task_list.itemWidget(item)
            if card is not None:
                card.set_selected(item.isSelected())

        task = self._selected_task()
        if task is None:
            self._show_empty()
            return

        records = self.store.get(task['id'])
        pre, post = records.get('pre'), records.get('post')
        status = task.get('status', '')
        username = self.user.get('username', '')
        is_assignee = username in (task.get('assignees') or [])

        self.detail_title.setText(task.get('title') or '未命名任务')
        apply_pill(self.status_badge, status, padding='2px 12px')
        creators = '、'.join(task.get('assignees') or []) or '—'
        self.meta_label.setText(
            f'检修时间：{_fmt_time(task.get("start_time"))} ~ {_fmt_time(task.get("end_time"))}\n'
            f'指派人员：{creators}　　创建人：{task.get("creator") or "—"}'
        )
        self.tools_label.setText(f'所需工具：{format_tools(task.get("tools_required"))}')
        description = (task.get('description') or '').strip()
        self.desc_label.setText(f'任务说明：{description}' if description else '')
        self.desc_label.setVisible(bool(description))

        self.record_box.setText(self._records_text(task, pre, post))

        self.accept_button.setVisible(status == 'assigned')
        self.start_button.setVisible(status in ('accepted', 'completed'))
        self.complete_button.setVisible(status in ('accepted', 'completed'))

        self.start_button.setText('重新核对作业前工具' if pre else '开始作业')
        self.start_button.setEnabled(status == 'accepted' and is_assignee)
        self.complete_button.setEnabled(status == 'accepted' and is_assignee)
        if status == 'accepted' and not is_assignee:
            self.complete_button.setToolTip('该任务未指派给当前账号，无法操作')
            self.start_button.setToolTip('该任务未指派给当前账号，无法操作')
        elif status == 'accepted' and not pre:
            self.complete_button.setToolTip('请先完成作业前工具拍摄与核对')
            self.start_button.setToolTip('')
        else:
            self.complete_button.setToolTip('')
            self.start_button.setToolTip('')

    def _records_text(self, task: dict, pre: dict, post: dict) -> str:
        if not pre and not post:
            return '尚无识别记录\n开始作业后将记录作业前工具画面，完成作业时记录作业后画面并自动比对。'
        lines = []
        if pre:
            lines.append(
                f'【作业前】{pre.get("timestamp", "").replace("T", " ")[:19]}  '
                f'识别 {sum(pre.get("counts", {}).values())} 件\n'
                f'　{tool_compare.describe_required(pre.get("required_rows") or [])}'
            )
        if post:
            lines.append(
                f'【作业后】{post.get("timestamp", "").replace("T", " ")[:19]}  '
                f'识别 {sum(post.get("counts", {}).values())} 件\n'
                f'　{tool_compare.describe_snapshots(post.get("diff_rows") or [])}'
            )
        return '\n\n'.join(lines)

    def _show_empty(self):
        self.detail_title.setText('请选择任务')
        self.status_badge.setText('')
        self.status_badge.setStyleSheet('')
        self.meta_label.setText('')
        self.tools_label.setText('')
        self.desc_label.setText('')
        self.record_box.setText('尚无识别记录')
        self.accept_button.setVisible(False)
        self.start_button.setVisible(False)
        self.complete_button.setVisible(False)

    # ---------------- 动作 ----------------
    def _accept_task(self):
        task = self._selected_task()
        if not task or (self._worker is not None and self._worker.isRunning()):
            return
        username = self.user.get('username', '')
        self._lock_buttons()
        self._set_status('正在领取任务…', 'info')
        worker = FunctionWorker(lambda: self.client.accept_task(username, task['id']), self)
        worker.succeeded.connect(lambda _: self._set_status('任务已领取，可以开始作业', 'ok'))
        worker.failed.connect(self._on_tasks_failed)
        worker.finished.connect(self.refresh)
        self._worker = worker
        worker.start()

    def _start_work(self):
        task = self._selected_task()
        if not task:
            return
        if task.get('status') != 'accepted':
            self._set_status('只有已领取的任务才能开始作业', 'error')
            return
        if self.user.get('username') not in (task.get('assignees') or []):
            self._set_status('该任务未指派给当前账号，无法开始作业', 'error')
            return

        records = self.store.get(task['id'])
        dialog = ToolCheckDialog(
            task, 'pre', self.detector, self.publisher, self.user,
            before_record=records.get('pre'), parent=self,
        )
        if dialog.exec_() == ToolCheckDialog.Accepted and dialog.record:
            self.store.save_stage(task['id'], 'pre', dialog.record)
            self._on_selection_changed()
            self._set_status('作业前工具画面已记录，现场作业完成后点击“完成作业”', 'ok')

    def _complete_work(self):
        task = self._selected_task()
        if not task:
            return
        if task.get('status') != 'accepted':
            self._set_status('只有进行中的任务才能完成作业', 'error')
            return
        if self.user.get('username') not in (task.get('assignees') or []):
            self._set_status('该任务未指派给当前账号，无法完成作业', 'error')
            return

        records = self.store.get(task['id'])
        pre = records.get('pre')
        if not pre:
            self._set_status('请先点击“开始作业”并拍摄作业前工具画面', 'error')
            return

        dialog = ToolCheckDialog(
            task, 'post', self.detector, self.publisher, self.user,
            before_record=pre, parent=self,
        )
        if dialog.exec_() != ToolCheckDialog.Accepted or not dialog.record:
            return

        self.store.save_stage(task['id'], 'post', dialog.record)
        self._on_selection_changed()
        self._submit_complete(task)

    def _submit_complete(self, task: dict):
        if self._worker is not None and self._worker.isRunning():
            return
        username = self.user.get('username', '')
        self._lock_buttons()
        self._set_status('作业后画面已记录，正在提交任务完成…', 'info')

        worker = FunctionWorker(lambda: self.client.complete_task(username, task['id']), self)
        worker.succeeded.connect(lambda _: self._set_status('任务已完成，识别记录已保存', 'ok'))
        worker.failed.connect(self._on_tasks_failed)
        worker.finished.connect(self.refresh)
        self._worker = worker
        worker.start()

    def _lock_buttons(self):
        self.accept_button.setEnabled(False)
        self.start_button.setEnabled(False)
        self.complete_button.setEnabled(False)

    def _set_status(self, message: str, level: str):
        name = {'ok': 'StatusOk', 'error': 'StatusError'}.get(level, 'StatusInfo')
        self.status_label.setObjectName(name)
        self.status_label.setText(message)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)


class MainWindow(QMainWindow):
    logout_requested = pyqtSignal()

    def __init__(self, client: ApiClient, detector: ToolDetector, publisher: MqttPublisher,
                 user: dict, parent=None):
        super().__init__(parent)
        self.client = client
        self.detector = detector
        self.publisher = publisher
        self.user = user
        self.setWindowTitle(f'{CONFIG.APP_TITLE} - {user.get("name", "")}')
        self.resize(980, 700)
        self.setMinimumSize(920, 640)
        self._build_ui()

    def _build_ui(self):
        root = QWidget()
        root.setObjectName('MainRoot')
        layout = QVBoxLayout(root)
        layout.setContentsMargins(18, 16, 18, 12)
        layout.setSpacing(12)

        layout.addWidget(self._build_header())

        self.board = TaskBoardPage(self.client, self.detector, self.publisher, self.user)
        layout.addWidget(self.board, 1)

        footer = QLabel(
            f'主系统 {CONFIG.BASE_URL}    ·    MQTT 上报 {CONFIG.MQTT_TOPIC}    ·    边缘节点 RK3588'
        )
        footer.setObjectName('CardHint')
        layout.addWidget(footer)
        self.setCentralWidget(root)

    def _build_header(self) -> QWidget:
        header = QFrame()
        header.setObjectName('HeaderCard')
        layout = QHBoxLayout(header)
        layout.setContentsMargins(22, 12, 18, 12)
        layout.setSpacing(12)

        title = QLabel('检修任务管理')
        title.setObjectName('HeaderTitle')
        layout.addWidget(title)
        layout.addStretch(1)

        layout.addWidget(self._info_chip(
            '当前用户', f'{self.user.get("name") or self.user.get("username") or ""} · '
                        f'{self.user.get("employee_no") or "-"}'
        ))
        layout.addWidget(self._info_chip('角色', self.user.get('position') or '员工'))

        time_chip = QFrame()
        time_chip.setObjectName('InfoChip')
        time_layout = QVBoxLayout(time_chip)
        time_layout.setContentsMargins(12, 5, 12, 5)
        time_layout.setSpacing(0)
        label = QLabel('本地时间')
        label.setObjectName('InfoLabel')
        time_layout.addWidget(label)
        self.clock_label = QLabel('')
        self.clock_label.setObjectName('InfoValue')
        time_layout.addWidget(self.clock_label)
        layout.addWidget(time_chip)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_clock)
        self._timer.start(1000)
        self._update_clock()

        logout = QPushButton('退出登录')
        logout.setObjectName('LogoutButton')
        logout.setCursor(Qt.PointingHandCursor)
        logout.clicked.connect(self._logout)
        layout.addWidget(logout)
        return header

    @staticmethod
    def _info_chip(label_text: str, value_text: str) -> QWidget:
        chip = QFrame()
        chip.setObjectName('InfoChip')
        layout = QVBoxLayout(chip)
        layout.setContentsMargins(12, 5, 12, 5)
        layout.setSpacing(0)
        label = QLabel(label_text)
        label.setObjectName('InfoLabel')
        layout.addWidget(label)
        value = QLabel(value_text)
        value.setObjectName('InfoValue')
        layout.addWidget(value)
        return chip

    def _update_clock(self):
        self.clock_label.setText(datetime.now().strftime('%m/%d %H:%M:%S'))

    def _logout(self):
        self.logout_requested.emit()
        self.close()
