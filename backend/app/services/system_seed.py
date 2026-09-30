from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.position import Position
from app.models.system_setting import SystemSetting
from app.models.tool_type import ToolType
from app.models.tool_name import ToolName
from app.models.tool import Tool
from app.models.user import User


DEFAULT_SETTINGS = {
    'password_policy': {
        'min_length': 8,
        'require_uppercase': True,
        'require_lowercase': True,
        'require_number': True,
        'require_special': False,
        'session_timeout_minutes': 120,
        'max_login_retries': 5,
    },
    'alert_threshold': {
        'low_stock_threshold': 5,
        'detection_confidence_threshold': 0.8,
        'alert_dedup_seconds': 60,
    },
}

DEFAULT_TOOL_TYPES = [
    {'name': '电动工具', 'description': '电驱动类工具', 'sort_order': 10, 'enabled': True},
    {'name': '手动工具', 'description': '人工操作类工具', 'sort_order': 20, 'enabled': True},
    {'name': '测量工具', 'description': '测量检测类工具', 'sort_order': 30, 'enabled': True},
    {'name': '安全设备', 'description': '安全防护设备', 'sort_order': 40, 'enabled': True},
]

DEFAULT_TOOL_NAMES = [
    {'name': '冲击电钻', 'description': '', 'sort_order': 10, 'enabled': True},
    {'name': '手动扳手', 'description': '', 'sort_order': 20, 'enabled': True},
    {'name': '套筒扳手', 'description': '', 'sort_order': 30, 'enabled': True},
    {'name': '手动螺丝刀', 'description': '', 'sort_order': 40, 'enabled': True},
    {'name': '电动角磨机', 'description': '', 'sort_order': 50, 'enabled': True},
    {'name': '手动钢丝钳', 'description': '', 'sort_order': 60, 'enabled': True},
]

DEFAULT_POSITIONS = [
    {'name': '系统管理员', 'description': '平台管理与维护', 'sort_order': 10, 'enabled': True},
    {'name': '检修主管', 'description': '任务下发与进度管控', 'sort_order': 20, 'enabled': True},
    {'name': '检修员', 'description': '一线检修作业人员', 'sort_order': 30, 'enabled': True},
]


async def seed_system_configs(session: AsyncSession) -> None:
    for key, value in DEFAULT_SETTINGS.items():
        row = await session.scalar(select(SystemSetting).where(SystemSetting.setting_key == key))
        if not row:
            session.add(SystemSetting(setting_key=key, setting_value=value, updated_by='system'))

    for item in DEFAULT_TOOL_TYPES:
        exists = await session.scalar(select(ToolType).where(ToolType.name == item['name']))
        if not exists:
            session.add(ToolType(**item))

    for item in DEFAULT_TOOL_NAMES:
        exists = await session.scalar(select(ToolName).where(ToolName.name == item['name']))
        if not exists:
            session.add(ToolName(**item))

    for item in DEFAULT_POSITIONS:
        exists = await session.scalar(select(Position).where(Position.name == item['name']))
        if not exists:
            session.add(Position(**item))

    await sync_tool_names_from_tools(session)

    await migrate_permission_names(session)

    await session.commit()


async def migrate_permission_names(session: AsyncSession) -> int:
    users = (await session.scalars(select(User))).all()
    updated = 0
    for user in users:
        perms = list(user.permissions or [])
        if '权限管理' in perms:
            perms = ['用户管理' if p == '权限管理' else p for p in perms]
            user.permissions = perms
            updated += 1
    if updated:
        await session.flush()
    return updated


async def sync_tool_names_from_tools(session: AsyncSession) -> int:
    rows = (await session.scalars(select(Tool.tool_name).distinct())).all()
    added = 0
    for name in rows:
        if not name:
            continue
        exists = await session.scalar(select(ToolName).where(ToolName.name == name))
        if not exists:
            session.add(ToolName(name=name, description='', sort_order=100, enabled=True))
            added += 1
    return added
