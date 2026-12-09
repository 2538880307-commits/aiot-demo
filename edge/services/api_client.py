"""主系统后端接口封装：登录、权限、检修任务。"""
import requests

from config import CONFIG


class ApiError(Exception):
    """后端接口返回的业务错误。"""

    def __init__(self, message: str, status_code: int = 0):
        super().__init__(message)
        self.status_code = status_code


class ApiClient:
    def __init__(self, base_url: str = None, timeout: float = None):
        self.base_url = (base_url or CONFIG.BASE_URL).rstrip('/')
        self.timeout = timeout or CONFIG.REQUEST_TIMEOUT
        self.session = requests.Session()

    # ---------- 内部工具 ----------
    def _request(self, method: str, path: str, **kwargs):
        url = f'{self.base_url}{path}'
        try:
            response = self.session.request(method, url, timeout=self.timeout, **kwargs)
        except requests.RequestException as exc:
            raise ApiError(f'无法连接主系统（{self.base_url}）：{exc}') from exc

        if response.status_code >= 400:
            detail = ''
            try:
                payload = response.json()
                detail = payload.get('detail') if isinstance(payload, dict) else ''
            except ValueError:
                detail = response.text[:200]
            if isinstance(detail, list):
                detail = '；'.join(str(item.get('msg', item)) if isinstance(item, dict) else str(item) for item in detail)
            raise ApiError(str(detail) or f'请求失败（HTTP {response.status_code}）', response.status_code)

        if response.status_code == 204:
            return None
        try:
            return response.json()
        except ValueError:
            return None

    # ---------- 认证 ----------
    def login(self, username: str, password: str) -> dict:
        return self._request('POST', '/api/v1/auth/login', json={'username': username, 'password': password})

    def get_permissions(self, username: str) -> list:
        data = self._request('GET', '/api/v1/users/me/permissions', params={'username': username})
        return list((data or {}).get('permissions') or [])

    # ---------- 检修任务 ----------
    def list_tasks(self, username: str) -> list:
        data = self._request('GET', '/api/v1/maintenance-tasks', params={'requester_username': username})
        return list((data or {}).get('items') or [])

    def accept_task(self, username: str, task_id: int) -> dict:
        return self._request(
            'PUT',
            f'/api/v1/maintenance-tasks/{task_id}/accept',
            params={'requester_username': username},
        )

    def complete_task(self, username: str, task_id: int) -> dict:
        return self._request(
            'PUT',
            f'/api/v1/maintenance-tasks/{task_id}/complete',
            params={'requester_username': username},
        )
