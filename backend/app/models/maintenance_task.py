from datetime import datetime

from sqlalchemy import DateTime, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class MaintenanceTask(Base):
    __tablename__ = 'maintenance_tasks'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default='')
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    # 任务所需工具及数量: [{"tool_name": "冲击电钻", "quantity": 2}, ...]
    tools_required: Mapped[list[dict]] = mapped_column(JSON, default=list)
    # 被指派的人员用户名列表
    assignees: Mapped[list[str]] = mapped_column(JSON, default=list)
    # 创建人（管理员）
    creator: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # 状态: draft / assigned / accepted / completed / cancelled
    status: Mapped[str] = mapped_column(String(32), default='draft', index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
