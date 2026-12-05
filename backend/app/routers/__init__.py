"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。

案例引用审批是跨模块的专用工作流，必须在通用 /api/{module} 资源路由之前注册，
否则 /api/citation/... 会被通用模块分派抢先匹配。
"""
from __future__ import annotations

from app.routers import citation, dashboard, resource

ROUTERS = [dashboard, citation, resource]
