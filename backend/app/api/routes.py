import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from sqlalchemy import String, delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db
from app.models.operation_log import OperationLog
from app.models.system_setting import SystemSetting
from app.models.tool import Tool
from app.models.tool_type import ToolType
from app.models.tool_name import ToolName
from app.models.position import Position
from app.models.user import User
from app.models.maintenance_task import MaintenanceTask
from app.schemas.health import HealthResponse
from app.schemas.tool import ToolCreate, ToolListResponse, ToolOut, ToolUpdate
from app.schemas.user import (
    PermissionOptionsResponse,
    UserCreate,
    UserListResponse,
    UserOut,
    UserPermissionsUpdate,
    UserUpdate,
)
from app.services.password_service import hash_password, verify_password
from app.services.tool_count_service import tool_count_service
from app.services.ws_manager import ws_manager

router = APIRouter()
PERMISSION_OPTIONS = ['工具管理', '工具识别', '用户管理', '系统设置']
SETTING_PASSWORD_POLICY = 'password_policy'
SETTING_ALERT_THRESHOLD = 'alert_threshold'


async def require_admin(requester_username: str, db: AsyncSession) -> User:
    requester = await db.scalar(select(User).where(User.username == requester_username))
    if not requester:
        raise HTTPException(status_code=404, detail='请求用户不存在')
    if requester.role != 'admin':
        raise HTTPException(status_code=403, detail='仅管理员可执行该操作')
    return requester




async def require_permission(requester_username: str, permission: str, db: AsyncSession) -> User:
    requester = await db.scalar(select(User).where(User.username == requester_username))
    if not requester:
        raise HTTPException(status_code=404, detail='请求用户不存在')
    if requester.role == 'admin':
        return requester
    if permission not in (requester.permissions or []):
        raise HTTPException(status_code=403, detail=f'缺少权限：{permission}')
    return requester

async def append_log(
    db: AsyncSession,
    module: str,
    action: str,
    actor: str,
    target: str = '',
    detail: dict | None = None,
) -> None:
    try:
        db.add(
            OperationLog(
                module=module,
                action=action,
                actor=actor,
                target=target,
                detail_json=detail or {},
            )
        )
        await db.commit()
    except Exception as exc:
        await db.rollback()
        logging.getLogger('aiot').warning(f'操作日志写入失败: {exc}')


async def get_setting_value(db: AsyncSession, key: str, fallback: dict) -> dict:
    row = await db.scalar(select(SystemSetting).where(SystemSetting.setting_key == key))
    if not row:
        row = SystemSetting(setting_key=key, setting_value=fallback, updated_by='system')
        db.add(row)
        await db.commit()
        await db.refresh(row)
    return row.setting_value


@router.get('/health', response_model=HealthResponse)
async def health_check() -> HealthResponse:
    return HealthResponse(status='ok', service='backend')


@router.post('/api/v1/auth/login')
async def login(payload: dict, db: AsyncSession = Depends(get_db)) -> dict:
    username = str(payload.get('username', '')).strip()
    password = str(payload.get('password', ''))

    if not username or not password:
        raise HTTPException(status_code=400, detail='用户名和密码不能为空')

    user = await db.scalar(select(User).where(User.username == username))
    if not user:
        raise HTTPException(status_code=401, detail='用户名或密码错误')

    if not user.password_hash or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail='用户名或密码错误')

    return {
        'username': user.username,
        'employee_no': user.employee_no,
        'name': user.name,
        'department': user.department,
        'position': user.position,
        'role': user.role,
        'permissions': user.permissions or [],
        'role_key': user.role,
        'display_name': user.name,
        'login_at': datetime.now(timezone.utc).isoformat(),
    }


@router.get('/api/v1/stats')
async def stats(db: AsyncSession = Depends(get_db)) -> dict:
    tools_total = await db.scalar(select(func.count()).select_from(Tool))
    return {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'total_detections': int(tools_total or 0),
        'active_alerts': 0,
        'sites_online': 1,
    }


@router.get('/api/v1/permissions/options', response_model=PermissionOptionsResponse)
async def list_permission_options() -> PermissionOptionsResponse:
    return PermissionOptionsResponse(items=PERMISSION_OPTIONS)


@router.get('/api/v1/settings/password-policy')
async def get_password_policy(db: AsyncSession = Depends(get_db)) -> dict:
    fallback = {
        'min_length': 8,
        'require_uppercase': True,
        'require_lowercase': True,
        'require_number': True,
        'require_special': False,
        'session_timeout_minutes': 120,
        'max_login_retries': 5,
    }
    value = await get_setting_value(db, SETTING_PASSWORD_POLICY, fallback)
    return {'setting_key': SETTING_PASSWORD_POLICY, 'setting_value': value}


@router.put('/api/v1/settings/password-policy')
async def update_password_policy(
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)
    row = await db.scalar(select(SystemSetting).where(SystemSetting.setting_key == SETTING_PASSWORD_POLICY))
    if not row:
        row = SystemSetting(setting_key=SETTING_PASSWORD_POLICY)
        db.add(row)

    row.setting_value = payload
    row.updated_by = requester_username
    await db.commit()

    await append_log(
        db,
        module='系统设置',
        action='更新密码策略',
        actor=requester_username,
        target=SETTING_PASSWORD_POLICY,
        detail=payload,
    )
    return {'success': True, 'setting_value': payload}


@router.get('/api/v1/settings/alert-threshold')
async def get_alert_threshold(db: AsyncSession = Depends(get_db)) -> dict:
    fallback = {
        'low_stock_threshold': 5,
        'detection_confidence_threshold': 0.8,
        'alert_dedup_seconds': 60,
    }
    value = await get_setting_value(db, SETTING_ALERT_THRESHOLD, fallback)
    return {'setting_key': SETTING_ALERT_THRESHOLD, 'setting_value': value}


@router.put('/api/v1/settings/alert-threshold')
async def update_alert_threshold(
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)
    row = await db.scalar(select(SystemSetting).where(SystemSetting.setting_key == SETTING_ALERT_THRESHOLD))
    if not row:
        row = SystemSetting(setting_key=SETTING_ALERT_THRESHOLD)
        db.add(row)

    row.setting_value = payload
    row.updated_by = requester_username
    await db.commit()

    await append_log(
        db,
        module='系统设置',
        action='更新告警阈值',
        actor=requester_username,
        target=SETTING_ALERT_THRESHOLD,
        detail=payload,
    )
    return {'success': True, 'setting_value': payload}


@router.get('/api/v1/settings/tool-types')
async def list_tool_types(include_disabled: bool = Query(default=True), db: AsyncSession = Depends(get_db)) -> dict:
    query = select(ToolType)
    if not include_disabled:
        query = query.where(ToolType.enabled.is_(True))
    rows = (await db.scalars(query.order_by(ToolType.sort_order.asc(), ToolType.id.asc()))).all()
    return {
        'items': [
            {
                'id': row.id,
                'name': row.name,
                'description': row.description,
                'sort_order': row.sort_order,
                'enabled': row.enabled,
            }
            for row in rows
        ]
    }


@router.get('/api/v1/settings/tool-types/options')
async def list_tool_type_options(db: AsyncSession = Depends(get_db)) -> dict:
    rows = (
        await db.scalars(
            select(ToolType).where(ToolType.enabled.is_(True)).order_by(ToolType.sort_order.asc(), ToolType.id.asc())
        )
    ).all()
    return {'items': [row.name for row in rows]}


@router.post('/api/v1/settings/tool-types')
async def create_tool_type(
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    name = str(payload.get('name', '')).strip()
    if not name:
        raise HTTPException(status_code=400, detail='类型名称不能为空')

    exists = await db.scalar(select(ToolType).where(ToolType.name == name))
    if exists:
        raise HTTPException(status_code=409, detail='工具类型已存在')

    row = ToolType(
        name=name,
        description=str(payload.get('description', '')).strip(),
        sort_order=int(payload.get('sort_order', 100)),
        enabled=bool(payload.get('enabled', True)),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)

    await append_log(
        db,
        module='系统设置',
        action='新增工具类型',
        actor=requester_username,
        target=row.name,
        detail={'tool_type_id': row.id},
    )
    return {
        'id': row.id,
        'name': row.name,
        'description': row.description,
        'sort_order': row.sort_order,
        'enabled': row.enabled,
    }


@router.put('/api/v1/settings/tool-types/{tool_type_id}')
async def update_tool_type(
    tool_type_id: int,
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    row = await db.get(ToolType, tool_type_id)
    if not row:
        raise HTTPException(status_code=404, detail='工具类型不存在')

    name = str(payload.get('name', row.name)).strip()
    if not name:
        raise HTTPException(status_code=400, detail='类型名称不能为空')

    duplicate = await db.scalar(select(ToolType).where(ToolType.name == name, ToolType.id != tool_type_id))
    if duplicate:
        raise HTTPException(status_code=409, detail='工具类型已存在')

    old_name = row.name
    row.name = name
    row.description = str(payload.get('description', row.description)).strip()
    row.sort_order = int(payload.get('sort_order', row.sort_order))
    row.enabled = bool(payload.get('enabled', row.enabled))

    if old_name != row.name:
        tools = (await db.scalars(select(Tool).where(Tool.tool_type == old_name))).all()
        for item in tools:
            item.tool_type = row.name

    await db.commit()

    await append_log(
        db,
        module='系统设置',
        action='修改工具类型',
        actor=requester_username,
        target=row.name,
        detail={'tool_type_id': row.id},
    )
    return {
        'id': row.id,
        'name': row.name,
        'description': row.description,
        'sort_order': row.sort_order,
        'enabled': row.enabled,
    }


@router.delete('/api/v1/settings/tool-types/{tool_type_id}')
async def delete_tool_type(
    tool_type_id: int,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    row = await db.get(ToolType, tool_type_id)
    if not row:
        raise HTTPException(status_code=404, detail='工具类型不存在')

    using_count = await db.scalar(select(func.count()).select_from(Tool).where(Tool.tool_type == row.name))
    if using_count and using_count > 0:
        raise HTTPException(status_code=409, detail='该工具类型仍在使用，无法删除')

    deleted_name = row.name
    await db.delete(row)
    await db.commit()

    await append_log(
        db,
        module='系统设置',
        action='删除工具类型',
        actor=requester_username,
        target=deleted_name,
        detail={'tool_type_id': tool_type_id},
    )
    return {'success': True}


@router.get('/api/v1/settings/tool-names')
async def list_tool_names(include_disabled: bool = Query(default=True), db: AsyncSession = Depends(get_db)) -> dict:
    query = select(ToolName)
    if not include_disabled:
        query = query.where(ToolName.enabled.is_(True))
    rows = (await db.scalars(query.order_by(ToolName.sort_order.asc(), ToolName.id.asc()))).all()
    return {
        'items': [
            {
                'id': row.id,
                'name': row.name,
                'description': row.description,
                'sort_order': row.sort_order,
                'enabled': row.enabled,
            }
            for row in rows
        ]
    }


@router.get('/api/v1/settings/tool-names/options')
async def list_tool_name_options(db: AsyncSession = Depends(get_db)) -> dict:
    rows = (
        await db.scalars(
            select(ToolName).where(ToolName.enabled.is_(True)).order_by(ToolName.sort_order.asc(), ToolName.id.asc())
        )
    ).all()
    return {'items': [row.name for row in rows]}


@router.post('/api/v1/settings/tool-names')
async def create_tool_name(
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    name = str(payload.get('name', '')).strip()
    if not name:
        raise HTTPException(status_code=400, detail='名称不能为空')

    exists = await db.scalar(select(ToolName).where(ToolName.name == name))
    if exists:
        raise HTTPException(status_code=409, detail='工具名称已存在')

    row = ToolName(
        name=name,
        description=str(payload.get('description', '')).strip(),
        sort_order=int(payload.get('sort_order', 100)),
        enabled=bool(payload.get('enabled', True)),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)

    await append_log(
        db,
        module='系统设置',
        action='新增工具名称',
        actor=requester_username,
        target=row.name,
        detail={'tool_name_id': row.id},
    )
    return {
        'id': row.id,
        'name': row.name,
        'description': row.description,
        'sort_order': row.sort_order,
        'enabled': row.enabled,
    }


@router.put('/api/v1/settings/tool-names/{tool_name_id}')
async def update_tool_name(
    tool_name_id: int,
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    row = await db.get(ToolName, tool_name_id)
    if not row:
        raise HTTPException(status_code=404, detail='工具名称不存在')

    name = str(payload.get('name', row.name)).strip()
    if not name:
        raise HTTPException(status_code=400, detail='名称不能为空')

    duplicate = await db.scalar(select(ToolName).where(ToolName.name == name, ToolName.id != tool_name_id))
    if duplicate:
        raise HTTPException(status_code=409, detail='工具名称已存在')

    old_name = row.name
    row.name = name
    row.description = str(payload.get('description', row.description)).strip()
    row.sort_order = int(payload.get('sort_order', row.sort_order))
    row.enabled = bool(payload.get('enabled', row.enabled))

    if old_name != row.name:
        tools = (await db.scalars(select(Tool).where(Tool.tool_name == old_name))).all()
        for item in tools:
            item.tool_name = row.name

    await db.commit()

    await append_log(
        db,
        module='系统设置',
        action='修改工具名称',
        actor=requester_username,
        target=row.name,
        detail={'tool_name_id': row.id},
    )
    return {
        'id': row.id,
        'name': row.name,
        'description': row.description,
        'sort_order': row.sort_order,
        'enabled': row.enabled,
    }


@router.delete('/api/v1/settings/tool-names/{tool_name_id}')
async def delete_tool_name(
    tool_name_id: int,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    row = await db.get(ToolName, tool_name_id)
    if not row:
        raise HTTPException(status_code=404, detail='工具名称不存在')

    using_count = await db.scalar(select(func.count()).select_from(Tool).where(Tool.tool_name == row.name))
    if using_count and using_count > 0:
        raise HTTPException(status_code=409, detail='该工具名称仍在使用，无法删除')

    deleted_name = row.name
    await db.delete(row)
    await db.commit()

    await append_log(
        db,
        module='系统设置',
        action='删除工具名称',
        actor=requester_username,
        target=deleted_name,
        detail={'tool_name_id': tool_name_id},
    )
    return {'success': True}


# ==================== 职位字典 ====================

@router.get('/api/v1/settings/positions')
async def list_positions(include_disabled: bool = Query(default=True), db: AsyncSession = Depends(get_db)) -> dict:
    query = select(Position)
    if not include_disabled:
        query = query.where(Position.enabled.is_(True))
    rows = (await db.scalars(query.order_by(Position.sort_order.asc(), Position.id.asc()))).all()
    return {
        'items': [
            {
                'id': row.id,
                'name': row.name,
                'description': row.description,
                'sort_order': row.sort_order,
                'enabled': row.enabled,
            }
            for row in rows
        ]
    }


@router.get('/api/v1/settings/positions/options')
async def list_position_options(db: AsyncSession = Depends(get_db)) -> dict:
    rows = (
        await db.scalars(
            select(Position).where(Position.enabled.is_(True)).order_by(Position.sort_order.asc(), Position.id.asc())
        )
    ).all()
    return {'items': [row.name for row in rows]}


@router.post('/api/v1/settings/positions')
async def create_position(
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    name = str(payload.get('name', '')).strip()
    if not name:
        raise HTTPException(status_code=400, detail='职位名称不能为空')

    exists = await db.scalar(select(Position).where(Position.name == name))
    if exists:
        raise HTTPException(status_code=409, detail='职位已存在')

    row = Position(
        name=name,
        description=str(payload.get('description', '')).strip(),
        sort_order=int(payload.get('sort_order', 100)),
        enabled=bool(payload.get('enabled', True)),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)

    await append_log(
        db,
        module='系统设置',
        action='新增职位',
        actor=requester_username,
        target=row.name,
        detail={'position_id': row.id},
    )
    return {
        'id': row.id,
        'name': row.name,
        'description': row.description,
        'sort_order': row.sort_order,
        'enabled': row.enabled,
    }


@router.put('/api/v1/settings/positions/{position_id}')
async def update_position(
    position_id: int,
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    row = await db.get(Position, position_id)
    if not row:
        raise HTTPException(status_code=404, detail='职位不存在')

    name = str(payload.get('name', row.name)).strip()
    if not name:
        raise HTTPException(status_code=400, detail='职位名称不能为空')

    duplicate = await db.scalar(select(Position).where(Position.name == name, Position.id != position_id))
    if duplicate:
        raise HTTPException(status_code=409, detail='职位已存在')

    old_name = row.name
    row.name = name
    row.description = str(payload.get('description', row.description)).strip()
    row.sort_order = int(payload.get('sort_order', row.sort_order))
    row.enabled = bool(payload.get('enabled', row.enabled))

    # 职位名称变更时，同步更新用户表中使用该职位的记录
    if old_name != row.name:
        users = (await db.scalars(select(User).where(User.position == old_name))).all()
        for user in users:
            user.position = row.name

    await db.commit()

    await append_log(
        db,
        module='系统设置',
        action='修改职位',
        actor=requester_username,
        target=row.name,
        detail={'position_id': row.id},
    )
    return {
        'id': row.id,
        'name': row.name,
        'description': row.description,
        'sort_order': row.sort_order,
        'enabled': row.enabled,
    }


@router.delete('/api/v1/settings/positions/{position_id}')
async def delete_position(
    position_id: int,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    row = await db.get(Position, position_id)
    if not row:
        raise HTTPException(status_code=404, detail='职位不存在')

    # 检查是否有用户在使用该职位
    using_count = await db.scalar(select(func.count()).select_from(User).where(User.position == row.name))
    if using_count and using_count > 0:
        raise HTTPException(status_code=409, detail=f'该职位仍有 {using_count} 名用户在使用，无法删除')

    deleted_name = row.name
    await db.delete(row)
    await db.commit()

    await append_log(
        db,
        module='系统设置',
        action='删除职位',
        actor=requester_username,
        target=deleted_name,
        detail={'position_id': position_id},
    )
    return {'success': True}


@router.post('/api/v1/users/batch-delete')
async def batch_delete_users(
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    requester = await require_admin(requester_username, db)
    ids = payload.get('ids', [])
    if not isinstance(ids, list) or not ids:
        raise HTTPException(status_code=400, detail='ids 不能为空')

    safe_ids = [uid for uid in ids if isinstance(uid, int) and uid != requester.id]
    deleted_count = 0
    if safe_ids:
        result = await db.execute(delete(User).where(User.id.in_(safe_ids)))
        deleted_count = result.rowcount
        await db.commit()

    await append_log(
        db,
        module='用户管理',
        action='批量删除用户',
        actor=requester_username,
        target='batch',
        detail={'requested': ids, 'deleted': safe_ids, 'count': deleted_count},
    )
    return {'success': True, 'deleted_count': deleted_count}


@router.get('/api/v1/settings/operation-logs')
async def list_operation_logs(
    requester_username: str = Query(...),
    module: str = Query(default=''),
    action: str = Query(default=''),
    actor: str = Query(default=''),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    query = select(OperationLog)
    if module:
        query = query.where(OperationLog.module.ilike(f'%{module.strip()}%'))
    if action:
        query = query.where(OperationLog.action.ilike(f'%{action.strip()}%'))
    if actor:
        query = query.where(OperationLog.actor.ilike(f'%{actor.strip()}%'))

    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    offset = (page - 1) * page_size
    items = (await db.scalars(query.order_by(OperationLog.timestamp.desc()).offset(offset).limit(page_size))).all()

    return {
        'total': int(total or 0),
        'items': [
            {
                'id': row.id,
                'module': row.module,
                'action': row.action,
                'actor': row.actor,
                'target': row.target,
                'detail_json': row.detail_json,
                'timestamp': row.timestamp.isoformat() if row.timestamp else '',
            }
            for row in items
        ],
    }


@router.get('/api/v1/users/me', response_model=UserOut)
async def get_me(username: str = Query(...), db: AsyncSession = Depends(get_db)) -> UserOut:
    user = await db.scalar(select(User).where(User.username == username))
    if not user:
        raise HTTPException(status_code=404, detail='用户不存在')
    return UserOut.model_validate(user)


@router.get('/api/v1/users', response_model=UserListResponse)
async def list_users(
    requester_username: str = Query(...),
    employee_no: str = Query(default=''),
    name: str = Query(default=''),
    department: str = Query(default=''),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> UserListResponse:
    await require_admin(requester_username, db)

    query = select(User)
    if employee_no:
        query = query.where(User.employee_no.ilike(f'%{employee_no.strip()}%'))
    if name:
        query = query.where(User.name.ilike(f'%{name.strip()}%'))
    if department:
        query = query.where(User.department.ilike(f'%{department.strip()}%'))

    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    offset = (page - 1) * page_size
    items = (await db.scalars(query.order_by(User.id.desc()).offset(offset).limit(page_size))).all()
    return UserListResponse(total=int(total or 0), items=[UserOut.model_validate(item) for item in items])


@router.post('/api/v1/users', response_model=UserOut)
async def create_user(
    payload: UserCreate,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    await require_admin(requester_username, db)

    by_username = await db.scalar(select(User).where(User.username == payload.username))
    if by_username:
        raise HTTPException(status_code=409, detail='用户名已存在')

    by_employee_no = await db.scalar(select(User).where(User.employee_no == payload.employee_no))
    if by_employee_no:
        raise HTTPException(status_code=409, detail='工号已存在')

    permissions = [perm for perm in payload.permissions if perm in PERMISSION_OPTIONS]
    user = User(
        **payload.model_dump(exclude={'permissions', 'password'}),
        password_hash=hash_password(payload.password),
        permissions=permissions,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    await append_log(
        db,
        module='用户管理',
        action='新增用户',
        actor=requester_username,
        target=user.username,
        detail={'user_id': user.id},
    )
    return UserOut.model_validate(user)


@router.put('/api/v1/users/{user_id}', response_model=UserOut)
async def update_user(
    user_id: int,
    payload: UserUpdate,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    await require_admin(requester_username, db)

    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail='用户不存在')

    duplicate_username = await db.scalar(
        select(User).where(User.username == payload.username, User.id != user_id)
    )
    if duplicate_username:
        raise HTTPException(status_code=409, detail='用户名已存在')

    duplicate_employee_no = await db.scalar(
        select(User).where(User.employee_no == payload.employee_no, User.id != user_id)
    )
    if duplicate_employee_no:
        raise HTTPException(status_code=409, detail='工号已存在')

    for key, value in payload.model_dump().items():
        setattr(user, key, value)

    await db.commit()
    await db.refresh(user)

    await append_log(
        db,
        module='用户管理',
        action='修改用户',
        actor=requester_username,
        target=user.username,
        detail={'user_id': user.id},
    )
    return UserOut.model_validate(user)


@router.put('/api/v1/users/{user_id}/permissions', response_model=UserOut)
async def update_user_permissions(
    user_id: int,
    payload: UserPermissionsUpdate,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    await require_admin(requester_username, db)

    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail='用户不存在')

    user.permissions = [perm for perm in payload.permissions if perm in PERMISSION_OPTIONS]
    await db.commit()
    await db.refresh(user)

    await append_log(
        db,
        module='用户管理',
        action='分配权限',
        actor=requester_username,
        target=user.username,
        detail={'permissions': user.permissions},
    )
    return UserOut.model_validate(user)


@router.delete('/api/v1/users/{user_id}')
async def delete_user(
    user_id: int,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    requester = await require_admin(requester_username, db)

    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail='用户不存在')

    if user.id == requester.id:
        raise HTTPException(status_code=400, detail='不能删除当前登录管理员账号')

    deleted_username = user.username
    await db.delete(user)
    await db.commit()

    await append_log(
        db,
        module='用户管理',
        action='删除用户',
        actor=requester_username,
        target=deleted_username,
        detail={'user_id': user_id},
    )
    return {'success': True}


@router.get('/api/v1/users/me/permissions')
async def get_my_permissions(username: str = Query(...), db: AsyncSession = Depends(get_db)) -> dict:
    user = await db.scalar(select(User).where(User.username == username))
    if not user:
        raise HTTPException(status_code=404, detail='用户不存在')

    return {'username': user.username, 'permissions': user.permissions}


@router.get('/api/v1/tools', response_model=ToolListResponse)
async def list_tools(
    requester_username: str = Query(...),
    tool_code: str = Query(default=''),
    tool_type: str = Query(default=''),
    tool_name: str = Query(default=''),
    stock: str = Query(default=''),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> ToolListResponse:
    await require_permission(requester_username, '工具管理', db)
    query = select(Tool)

    if tool_code:
        query = query.where(Tool.tool_code.ilike(f'%{tool_code.strip()}%'))
    if tool_type:
        query = query.where(Tool.tool_type == tool_type)
    if tool_name:
        query = query.where(Tool.tool_name.ilike(f'%{tool_name.strip()}%'))
    if stock:
        query = query.where(func.cast(Tool.stock, String).ilike(f'%{stock.strip()}%'))

    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    offset = (page - 1) * page_size
    items = (await db.scalars(query.order_by(Tool.id.desc()).offset(offset).limit(page_size))).all()

    return ToolListResponse(total=int(total or 0), items=[ToolOut.model_validate(item) for item in items])


@router.post('/api/v1/tools', response_model=ToolOut)
async def create_tool(
    payload: ToolCreate,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> ToolOut:
    await require_permission(requester_username, '工具管理', db)
    exists = await db.scalar(select(Tool).where(Tool.tool_code == payload.tool_code))
    if exists:
        raise HTTPException(status_code=409, detail='工具编码已存在')

    valid_type = await db.scalar(select(ToolType).where(ToolType.name == payload.tool_type, ToolType.enabled.is_(True)))
    if not valid_type:
        raise HTTPException(status_code=400, detail='工具类型无效或已禁用')

    tool = Tool(**payload.model_dump())
    db.add(tool)
    await db.commit()
    await db.refresh(tool)

    await append_log(
        db,
        module='工具管理',
        action='新增工具',
        actor=requester_username,
        target=tool.tool_code,
        detail={
            'tool_id': tool.id,
            'tool_code': tool.tool_code,
            'tool_name': tool.tool_name,
            'tool_type': tool.tool_type,
            'stock': tool.stock,
        },
    )
    return ToolOut.model_validate(tool)


@router.put('/api/v1/tools/{tool_id}', response_model=ToolOut)
async def update_tool(
    tool_id: int,
    payload: ToolUpdate,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> ToolOut:
    await require_permission(requester_username, '工具管理', db)
    tool = await db.get(Tool, tool_id)
    if not tool:
        raise HTTPException(status_code=404, detail='工具不存在')

    duplicate = await db.scalar(select(Tool).where(Tool.tool_code == payload.tool_code, Tool.id != tool_id))
    if duplicate:
        raise HTTPException(status_code=409, detail='工具编码已存在')

    valid_type = await db.scalar(select(ToolType).where(ToolType.name == payload.tool_type, ToolType.enabled.is_(True)))
    if not valid_type:
        raise HTTPException(status_code=400, detail='工具类型无效或已禁用')

    # 修改前记录旧值
    track_fields = ['tool_code', 'tool_name', 'tool_type', 'stock', 'team']
    old_values = {k: getattr(tool, k) for k in track_fields}

    for key, value in payload.model_dump().items():
        setattr(tool, key, value)

    # 对比新旧值，构建变更明细
    changes = {}
    for k in track_fields:
        new_val = getattr(tool, k)
        if old_values[k] != new_val:
            changes[k] = {'from': old_values[k], 'to': new_val}

    await db.commit()
    await db.refresh(tool)

    await append_log(
        db,
        module='工具管理',
        action='修改工具',
        actor=requester_username,
        target=tool.tool_code,
        detail={
            'tool_id': tool.id,
            'tool_code': tool.tool_code,
            'tool_name': tool.tool_name,
            'changes': changes,
        },
    )
    return ToolOut.model_validate(tool)


@router.delete('/api/v1/tools/{tool_id}')
async def delete_tool(
    tool_id: int,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_permission(requester_username, '工具管理', db)
    tool = await db.get(Tool, tool_id)
    if not tool:
        raise HTTPException(status_code=404, detail='工具不存在')

    # 删除前记录工具快照
    snapshot = {
        'tool_id': tool.id,
        'tool_code': tool.tool_code,
        'tool_name': tool.tool_name,
        'tool_type': tool.tool_type,
        'stock': tool.stock,
        'team': tool.team,
    }

    await db.delete(tool)
    await db.commit()

    await append_log(
        db,
        module='工具管理',
        action='删除工具',
        actor=requester_username,
        target=snapshot['tool_code'],
        detail=snapshot,
    )
    return {'success': True}


@router.post('/api/v1/tools/batch-delete')
async def batch_delete_tools(
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_permission(requester_username, '工具管理', db)
    ids = payload.get('ids', [])
    if not isinstance(ids, list) or not ids:
        raise HTTPException(status_code=400, detail='ids 不能为空')

    # 删除前查询工具快照
    targets = (await db.scalars(select(Tool).where(Tool.id.in_(ids)))).all()
    snapshots = [
        {
            'tool_id': t.id,
            'tool_code': t.tool_code,
            'tool_name': t.tool_name,
            'tool_type': t.tool_type,
            'stock': t.stock,
        }
        for t in targets
    ]

    await db.execute(delete(Tool).where(Tool.id.in_(ids)))
    await db.commit()

    await append_log(
        db,
        module='工具管理',
        action='批量删除工具',
        actor=requester_username,
        target='batch',
        detail={
            'count': len(snapshots),
            'tools': snapshots,
        },
    )
    return {'success': True}


@router.get('/api/v1/tools/trend')
async def get_tool_trend(
    start_date: str = Query(default=''),
    end_date: str = Query(default=''),
    tool_names: str = Query(default=''),
    db: AsyncSession = Depends(get_db),
) -> dict:
    from datetime import timedelta

    # 1. 当前库存（真实值，作为锚点）
    current_tools = (await db.scalars(select(Tool))).all()
    current_stock = {}
    for t in current_tools:
        current_stock[t.tool_name] = current_stock.get(t.tool_name, 0) + (t.stock or 0)

    # 2. 操作日志（始终查全部，确保基线准确）
    logs = (await db.scalars(
        select(OperationLog)
        .where(OperationLog.module == '工具管理')
        .order_by(OperationLog.timestamp.asc())
    )).all()

    # 3. 按天提取变动
    daily_ops = {}  # { '2025-06-01': [(tool_name, stock_delta), ...] }
    tool_names_from_logs = set()

    for log in logs:
        day_key = log.timestamp.strftime('%Y-%m-%d')
        if day_key not in daily_ops:
            daily_ops[day_key] = []

        detail = log.detail_json or {}

        if log.action == '新增工具':
            name = detail.get('tool_name', log.target)
            stock = detail.get('stock', 0)
            tool_names_from_logs.add(name)
            daily_ops[day_key].append((name, stock))

        elif log.action == '删除工具':
            name = detail.get('tool_name', log.target)
            stock = detail.get('stock', 0)
            tool_names_from_logs.add(name)
            daily_ops[day_key].append((name, -stock))

        elif log.action == '修改工具':
            changes = detail.get('changes', {})
            if 'stock' in changes:
                name = detail.get('tool_name', log.target)
                delta = changes['stock']['to'] - changes['stock']['from']
                if delta != 0:
                    tool_names_from_logs.add(name)
                    daily_ops[day_key].append((name, delta))

        elif log.action == '批量删除工具':
            for t in detail.get('tools', []):
                name = t.get('tool_name', '')
                stock = t.get('stock', 0)
                tool_names_from_logs.add(name)
                daily_ops[day_key].append((name, -stock))

    # 合并工具名称：当前库存 + 日志中出现过的
    all_tool_names = set(current_stock.keys()) | tool_names_from_logs

    # 应用筛选
    if tool_names:
        filter_set = set(n.strip() for n in tool_names.split(','))
        all_tool_names = all_tool_names & filter_set

    if not all_tool_names:
        return {'dates': [], 'series': []}

    # 4. 构建日期列表：优先使用用户选择的日期范围，否则默认最近一周
    today = datetime.now().date()

    if daily_ops:
        log_earliest = min(datetime.strptime(d, '%Y-%m-%d').date() for d in daily_ops)
    else:
        log_earliest = today

    # 用户选择的日期范围优先，不选时默认最近一周
    if start_date:
        s = start_date[:10]  # 截取 YYYY-MM-DD 部分
        earliest = datetime.strptime(s, '%Y-%m-%d').date()
    else:
        earliest = max(log_earliest, today - timedelta(days=6))

    if end_date:
        e = end_date[:10]  # 截取 YYYY-MM-DD 部分
        today = min(today, datetime.strptime(e, '%Y-%m-%d').date())

    dates = []
    d = earliest
    while d <= today:
        dates.append(d.strftime('%Y-%m-%d'))
        d += timedelta(days=1)

    if not dates:
        return {'dates': [], 'series': []}

    # 5. 以当前库存为锚点，反推初始库存，再正向按天构建趋势
    total_deltas = {n: 0 for n in all_tool_names}
    for day_ops in daily_ops.values():
        for name, delta in day_ops:
            if name in total_deltas:
                total_deltas[name] += delta

    initial_stock = {}
    for n in all_tool_names:
        initial_stock[n] = max(0, current_stock.get(n, 0) - total_deltas.get(n, 0))

    # 正向按天累计
    cumulative = dict(initial_stock)
    series_data = {n: [] for n in all_tool_names}

    for date_str in dates:
        # 当天变动前的值（继承前一天）
        for n in all_tool_names:
            series_data[n].append(cumulative[n])

        # 应用当天变动
        for name, delta in daily_ops.get(date_str, []):
            if name in cumulative:
                cumulative[name] = max(0, cumulative[name] + delta)

        # 更新当天为变动后的值
        for n in all_tool_names:
            series_data[n][-1] = cumulative[n]

    # 今天的数据点使用当前真实库存（确保准确）
    for n in all_tool_names:
        if n in current_stock:
            series_data[n][-1] = current_stock[n]

    return {
        'dates': dates,
        'series': [
            {'name': n, 'data': series_data[n]}
            for n in sorted(all_tool_names)
        ]
    }


# ==================== 检修任务管理 ====================

@router.get('/api/v1/maintenance-tasks')
async def list_maintenance_tasks(
    status: str = Query(default=''),
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    requester = await db.scalar(select(User).where(User.username == requester_username))
    if not requester:
        raise HTTPException(status_code=404, detail='用户不存在')

    query = select(MaintenanceTask)

    # 管理员看全部，员工只看分配给自己的
    if requester.role != 'admin':
        query = query.where(text(f"maintenance_tasks.assignees::jsonb @> '{json.dumps([requester_username])}'"))

    if status:
        query = query.where(MaintenanceTask.status == status)

    rows = (await db.scalars(query.order_by(MaintenanceTask.created_at.desc()))).all()
    return {
        'items': [
            {
                'id': r.id,
                'title': r.title,
                'description': r.description,
                'start_time': r.start_time.isoformat() if r.start_time else None,
                'end_time': r.end_time.isoformat() if r.end_time else None,
                'tools_required': r.tools_required or [],
                'assignees': r.assignees or [],
                'creator': r.creator,
                'status': r.status,
                'created_at': r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.get('/api/v1/maintenance-tasks/{task_id}')
async def get_maintenance_task(
    task_id: int,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    row = await db.get(MaintenanceTask, task_id)
    if not row:
        raise HTTPException(status_code=404, detail='任务不存在')

    # 权限检查：管理员或被指派人可查看
    requester = await db.scalar(select(User).where(User.username == requester_username))
    if requester.role != 'admin' and requester_username not in (row.assignees or []):
        raise HTTPException(status_code=403, detail='无权查看此任务')

    return {
        'id': row.id,
        'title': row.title,
        'description': row.description,
        'start_time': row.start_time.isoformat() if row.start_time else None,
        'end_time': row.end_time.isoformat() if row.end_time else None,
        'tools_required': row.tools_required or [],
        'assignees': row.assignees or [],
        'creator': row.creator,
        'status': row.status,
        'created_at': row.created_at.isoformat() if row.created_at else None,
        'updated_at': row.updated_at.isoformat() if row.updated_at else None,
    }


@router.post('/api/v1/maintenance-tasks')
async def create_maintenance_task(
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    title = str(payload.get('title', '')).strip()
    if not title:
        raise HTTPException(status_code=400, detail='任务标题不能为空')

    start_str = payload.get('start_time', '')
    end_str = payload.get('end_time', '')
    if not start_str or not end_str:
        raise HTTPException(status_code=400, detail='请指定检修时间段')

    try:
        start_time = datetime.fromisoformat(start_str.replace('Z', '+00:00').replace('+00:00', ''))
        end_time = datetime.fromisoformat(end_str.replace('Z', '+00:00').replace('+00:00', ''))
    except Exception:
        raise HTTPException(status_code=400, detail='时间格式错误，请使用 YYYY-MM-DD HH:MM')

    if start_time >= end_time:
        raise HTTPException(status_code=400, detail='结束时间必须晚于开始时间')

    assignees = payload.get('assignees', [])
    tools_required = payload.get('tools_required', [])

    # 验证被指派人员存在
    if assignees:
        for username in assignees:
            user = await db.scalar(select(User).where(User.username == username))
            if not user:
                raise HTTPException(status_code=404, detail=f'用户 {username} 不存在')

    row = MaintenanceTask(
        title=title,
        description=str(payload.get('description', '')).strip(),
        start_time=start_time,
        end_time=end_time,
        tools_required=tools_required,
        assignees=assignees,
        creator=requester_username,
        status='draft',
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)

    await append_log(
        db,
        module='检修任务',
        action='创建任务',
        actor=requester_username,
        target=row.title,
        detail={'task_id': row.id, 'assignees': assignees, 'tools_required': tools_required},
    )

    return {'id': row.id, 'status': row.status}


@router.put('/api/v1/maintenance-tasks/{task_id}')
async def update_maintenance_task(
    task_id: int,
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    row = await db.get(MaintenanceTask, task_id)
    if not row:
        raise HTTPException(status_code=404, detail='任务不存在')

    if row.status in ('completed', 'cancelled'):
        raise HTTPException(status_code=400, detail='已完成或已取消的任务不可修改')

    if 'title' in payload and payload['title'].strip():
        row.title = payload['title'].strip()
    if 'description' in payload:
        row.description = str(payload['description']).strip()
    if 'start_time' in payload:
        row.start_time = datetime.fromisoformat(str(payload['start_time']))
    if 'end_time' in payload:
        row.end_time = datetime.fromisoformat(str(payload['end_time']))
    if 'tools_required' in payload:
        row.tools_required = payload['tools_required']
    if 'assignees' in payload:
        row.assignees = payload['assignees']

    await db.commit()

    await append_log(
        db,
        module='检修任务',
        action='修改任务',
        actor=requester_username,
        target=row.title,
        detail={'task_id': row.id},
    )

    return {'id': row.id, 'status': row.status}


@router.put('/api/v1/maintenance-tasks/{task_id}/assign')
async def assign_maintenance_task(
    task_id: int,
    payload: dict,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    row = await db.get(MaintenanceTask, task_id)
    if not row:
        raise HTTPException(status_code=404, detail='任务不存在')
    if row.status not in ('draft', 'assigned'):
        raise HTTPException(status_code=400, detail='当前状态不允许下发')

    assignees = payload.get('assignees', [])
    if not assignees:
        raise HTTPException(status_code=400, detail='请选择至少一名指派人员')

    for username in assignees:
        user = await db.scalar(select(User).where(User.username == username))
        if not user:
            raise HTTPException(status_code=404, detail=f'用户 {username} 不存在')

    row.assignees = assignees
    row.status = 'assigned'
    await db.commit()

    await append_log(
        db,
        module='检修任务',
        action='下发任务',
        actor=requester_username,
        target=row.title,
        detail={'task_id': row.id, 'assignees': assignees},
    )

    return {'id': row.id, 'status': row.status}


@router.put('/api/v1/maintenance-tasks/{task_id}/accept')
async def accept_maintenance_task(
    task_id: int,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    row = await db.get(MaintenanceTask, task_id)
    if not row:
        raise HTTPException(status_code=404, detail='任务不存在')
    if row.status != 'assigned':
        raise HTTPException(status_code=400, detail='当前状态不可领取')
    if requester_username not in (row.assignees or []):
        raise HTTPException(status_code=403, detail='您不是该任务的指派人员')

    row.status = 'accepted'
    await db.commit()

    await append_log(
        db,
        module='检修任务',
        action='领取任务',
        actor=requester_username,
        target=row.title,
        detail={'task_id': row.id},
    )

    return {'id': row.id, 'status': row.status}


@router.put('/api/v1/maintenance-tasks/{task_id}/complete')
async def complete_maintenance_task(
    task_id: int,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    row = await db.get(MaintenanceTask, task_id)
    if not row:
        raise HTTPException(status_code=404, detail='任务不存在')
    if row.status != 'accepted':
        raise HTTPException(status_code=400, detail='只有已领取的任务可以标记完成')
    if requester_username not in (row.assignees or []):
        raise HTTPException(status_code=403, detail='您不是该任务的指派人员')

    row.status = 'completed'
    await db.commit()

    await append_log(
        db,
        module='检修任务',
        action='完成任务',
        actor=requester_username,
        target=row.title,
        detail={'task_id': row.id},
    )

    return {'id': row.id, 'status': row.status}


@router.put('/api/v1/maintenance-tasks/{task_id}/cancel')
async def cancel_maintenance_task(
    task_id: int,
    requester_username: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await require_admin(requester_username, db)

    row = await db.get(MaintenanceTask, task_id)
    if not row:
        raise HTTPException(status_code=404, detail='任务不存在')
    if row.status in ('completed', 'cancelled'):
        raise HTTPException(status_code=400, detail='已完成或已取消的任务不可操作')

    row.status = 'cancelled'
    await db.commit()

    await append_log(
        db,
        module='检修任务',
        action='取消任务',
        actor=requester_username,
        target=row.title,
        detail={'task_id': row.id},
    )

    return {'id': row.id, 'status': row.status}


@router.websocket('/ws/alerts')
async def websocket_alerts(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            _ = await websocket.receive_text()
            await websocket.send_json({'type': 'pong'})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)

@router.post('/api/v1/tool-count/detect')
async def detect_tool_count(
    image: UploadFile = File(...),
    requester_username: str = Query(default='system'),
    db: AsyncSession = Depends(get_db),
) -> dict:
    settings = get_settings()
    actor = requester_username.strip() or 'system'
    await require_permission(actor, '工具识别', db)

    if not image.filename:
        await append_log(
            db,
            module='工具识别',
            action='识别失败',
            actor=actor,
            target='upload',
            detail={'reason': 'empty_filename'},
        )
        raise HTTPException(status_code=400, detail='图片文件不能为空')

    image_bytes = await image.read()
    max_size = settings.tool_count_max_image_mb * 1024 * 1024
    if len(image_bytes) > max_size:
        await append_log(
            db,
            module='工具识别',
            action='识别失败',
            actor=actor,
            target=image.filename,
            detail={'reason': 'image_too_large', 'size': len(image_bytes), 'max_size': max_size},
        )
        raise HTTPException(status_code=400, detail=f'图片大小不能超过 {settings.tool_count_max_image_mb}MB')

    try:
        result = tool_count_service.detect(image_bytes, image.filename)
        await append_log(
            db,
            module='工具识别',
            action='识别成功',
            actor=actor,
            target=image.filename,
            detail={
                'ready': bool(result.get('ready', False)),
                'total_count': int(result.get('total_count', 0) or 0),
                'by_class': result.get('by_class', {}),
            },
        )
        return result
    except RuntimeError as exc:
        result = {
            'ready': False,
            'message': str(exc),
            'total_count': 0,
            'by_class': {},
            'detections': [],
            'filename': image.filename,
        }
        await append_log(
            db,
            module='工具识别',
            action='识别失败',
            actor=actor,
            target=image.filename,
            detail={'reason': 'runtime_error', 'message': str(exc)},
        )
        return result
