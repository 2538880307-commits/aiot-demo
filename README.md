# AIoT 轨道交通检修工具监测平台

> 当前文档基于仓库现状（2026-09-30）更新，覆盖后端 FastAPI、前端 Vue3、Docker Compose 一键部署与全部业务模块。

## 1. 项目概览

本项目用于轨道交通检修场景的工具数字化管理与识别，当前已落地：

- 用户登录与基于角色/权限的访问控制
- 工具台账管理（增删改查、分页、筛选、批量删除、CSV 导出）
- 数据总览（工具库存分布、库存变化趋势）
- YOLO 工具识别（单图识别、检修前后数量对比）
- 检修任务派工（创建、下发、领取、完成、取消）
- 系统设置（密码策略、告警阈值、工具类型/工具名称/职位字典）
- 关键操作日志记录与查询

## 2. 技术栈

- 前端：Vue 3 + Vite + Element Plus + Vue Router + Axios + ECharts
- 后端：FastAPI + SQLAlchemy(Async) + Pydantic
- 数据层：PostgreSQL
- 中间件：Redis、EMQX（MQTT）
- AI 模型：Ultralytics YOLO（`best_tools.pt`）
- 部署：Docker Compose

## 3. 目录结构

```text
aiot-demo/
├── backend/                    # FastAPI 服务
│   └── app/
│       ├── api/routes.py       # 全部接口路由
│       ├── core/               # 配置、数据库会话
│       ├── models/             # SQLAlchemy 模型
│       ├── schemas/            # Pydantic 模型
│       └── services/           # 识别、种子、MQTT、WebSocket
├── frontend/                   # Vue 前端
│   └── src/
│       ├── api/http.js         # Axios 实例
│       ├── auth/session.js     # 会话（localStorage）
│       ├── router/index.js     # 路由与权限守卫
│       └── views/              # 页面（含 modules/ 业务模块）
├── infra/database/init/        # PostgreSQL 初始化脚本
├── docs/                       # 项目文档
├── best_tools.pt               # 工具识别模型文件（当前 Compose 挂载）
└── docker-compose.yml
```

## 4. 快速启动（推荐）

### 4.1 首次准备

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

如果通过 Docker Compose 启动，请确保 `backend/.env` 使用容器内服务名：

```env
POSTGRES_HOST=postgres
REDIS_HOST=redis
MQTT_HOST=mqtt
```

### 4.2 一键启动

```bash
docker compose up -d --build
```

访问地址：

- 前端：[http://localhost:5173](http://localhost:5173)
- 后端 Swagger：[http://localhost:8000/docs](http://localhost:8000/docs)
- EMQX 控制台：[http://localhost:18083](http://localhost:18083)

停止服务：

```bash
docker compose down
```

## 5. 本地开发启动（非 Docker）

### 5.1 后端

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

本地运行时可在 `backend/.env` 指定模型路径，例如：

```env
TOOL_COUNT_MODEL_PATH=/Users/xiaoba/work/aiot-demo/best_tools.pt
```

### 5.2 前端

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

## 6. 默认账号（仅空库首启时自动种子）

后端会在数据库为空时自动写入默认用户：

- 管理员：`admin / Admin@123`（角色 `admin`，权限：工具管理、用户管理、系统设置）
- 员工：`operator / Operator@123`（角色 `employee`，职位 `检修员`，权限：工具管理）

说明：

- 登录是后端接口鉴权（`POST /api/v1/auth/login`），不是前端硬编码登录。
- 默认员工账号初始权限为 `工具管理`，如需使用“工具识别”等模块，请由管理员在用户管理页分配。

## 7. 业务模块与权限

模块可见性由「业务权限」与「职位/角色」共同决定（前端路由守卫 + 后端接口校验）：

| 菜单 | 路由 | 可见规则 |
| --- | --- | --- |
| 工具管理 → 工具台账 | `/tool-recognition` | 权限 `工具管理` |
| 工具管理 → 数据总览 | `/tool-overview` | 权限 `工具管理` |
| 工具识别 | `/tool-count` | 权限 `工具识别` |
| 检修任务 | `/maintenance-tasks` | 管理员或职位为 `检修主管` |
| 我的任务 | `/my-task` | 职位为 `检修员` |
| 用户管理 | `/permission-management` | 权限 `用户管理` |
| 系统设置 | `/system-settings` | 权限 `系统设置` |

可用权限项：`工具管理`、`工具识别`、`用户管理`、`系统设置`。
职位字典默认值：`系统管理员`、`检修主管`、`检修员`。

### 7.1 检修任务状态流转

```text
draft（草稿） --下发--> assigned（待领取） --领取--> accepted（进行中） --完成--> completed
   |                        |                          |
   +------ 取消 ------------+--------------------------+-----> cancelled
```

- 管理员：创建、修改、下发、取消任务，可查看全部任务。
- 检修员：仅能看到分配给自己的任务，可领取与标记完成。

## 8. 当前核心接口

### 8.1 认证与基础

- `GET /health`
- `POST /api/v1/auth/login`
- `GET /api/v1/stats`
- `GET /api/v1/permissions/options`

### 8.2 工具管理

- `GET /api/v1/tools`
- `POST /api/v1/tools`
- `PUT /api/v1/tools/{tool_id}`
- `DELETE /api/v1/tools/{tool_id}`
- `POST /api/v1/tools/batch-delete`
- `GET /api/v1/tools/trend`（库存变化趋势，由操作日志反推）

### 8.3 工具识别

- `POST /api/v1/tool-count/detect`（`multipart/form-data`，字段名 `image`）
- `GET /api/v1/settings/operation-logs`（可筛选查看“工具识别”日志）

### 8.4 检修任务

- `GET /api/v1/maintenance-tasks`
- `GET /api/v1/maintenance-tasks/{task_id}`
- `POST /api/v1/maintenance-tasks`
- `PUT /api/v1/maintenance-tasks/{task_id}`
- `PUT /api/v1/maintenance-tasks/{task_id}/assign`
- `PUT /api/v1/maintenance-tasks/{task_id}/accept`
- `PUT /api/v1/maintenance-tasks/{task_id}/complete`
- `PUT /api/v1/maintenance-tasks/{task_id}/cancel`

### 8.5 用户管理

- `GET /api/v1/users`
- `POST /api/v1/users`
- `PUT /api/v1/users/{user_id}`
- `PUT /api/v1/users/{user_id}/permissions`
- `DELETE /api/v1/users/{user_id}`
- `POST /api/v1/users/batch-delete`
- `GET /api/v1/users/me`
- `GET /api/v1/users/me/permissions`

### 8.6 系统设置

- `GET/PUT /api/v1/settings/password-policy`
- `GET/PUT /api/v1/settings/alert-threshold`
- `GET /api/v1/settings/tool-types`、`GET /api/v1/settings/tool-types/options`
- `POST /api/v1/settings/tool-types`、`PUT/DELETE /api/v1/settings/tool-types/{tool_type_id}`
- `GET /api/v1/settings/tool-names`、`GET /api/v1/settings/tool-names/options`
- `POST /api/v1/settings/tool-names`、`PUT/DELETE /api/v1/settings/tool-names/{tool_name_id}`
- `GET /api/v1/settings/positions`、`GET /api/v1/settings/positions/options`
- `POST /api/v1/settings/positions`、`PUT/DELETE /api/v1/settings/positions/{position_id}`
- `GET /api/v1/settings/operation-logs`

## 9. 数据模型（核心）

1. `tools`：工具编码、类型、名称、库存、维护组、图片地址。
2. `users`：账号、工号、姓名、部门、职位、角色、权限、密码哈希。
3. `tool_types` / `tool_names` / `positions`：业务字典（名称、描述、排序、启用状态）。
4. `maintenance_tasks`：检修任务（标题、时间区间、所需工具、指派人员、创建人、状态）。
5. `system_settings`：系统参数（JSON 值）。
6. `operation_logs`：模块、动作、操作者、目标、详情、时间。

## 10. 已知运行要点

- `docker-compose.yml` 当前挂载模型文件为 `./best_tools.pt:/app/model/best.pt:ro`。
- 后端启动时会自动建表并执行种子初始化（工具、用户、系统配置、字典数据）。
- WebSocket 告警通道为 `/ws/alerts`，当前保持基础连通能力（`pong` 响应）。
- 鉴权当前通过 `requester_username` 查询参数传递，未引入 JWT。

## 11. 下一步建议

- 将登录态升级为 JWT（替代 query 参数传 `requester_username`）
- 补齐工具识别结果落库与告警闭环（打通 MQTT / WebSocket）
- 增加自动化测试（接口权限、识别流程、任务流转、关键设置项）