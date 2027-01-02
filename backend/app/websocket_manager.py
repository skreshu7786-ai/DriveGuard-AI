"""Real-time WebSocket connection manager with role & user-scoped broadcast."""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Optional

from fastapi import WebSocket

logger = logging.getLogger(__name__)


@dataclass
class ConnectedClient:
    websocket: WebSocket
    user_id: int
    role: str


class WebSocketManager:
    def __init__(self) -> None:
        self._clients: list[ConnectedClient] = []
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, user_id: int, role: str) -> None:
        await websocket.accept()
        async with self._lock:
            self._clients.append(ConnectedClient(websocket=websocket, user_id=user_id, role=role))
        logger.info("WS connected: user_id=%s role=%s (total=%d)", user_id, role, len(self._clients))

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._clients = [c for c in self._clients if c.websocket is not websocket]
        logger.info("WS disconnected (total=%d)", len(self._clients))

    async def broadcast(
        self,
        event: str,
        data: dict[str, Any],
        roles: Optional[set[str]] = None,
        target_user_id: Optional[int] = None,
    ) -> int:
        payload = {"event": event, "data": data}
        delivered = 0
        stale: list[WebSocket] = []
        async with self._lock:
            snapshot = list(self._clients)

        for client in snapshot:
            if roles and client.role not in roles:
                continue
            if target_user_id is not None and client.user_id != target_user_id:
                continue
            try:
                await client.websocket.send_json(payload)
                delivered += 1
            except Exception:
                stale.append(client.websocket)

        if stale:
            async with self._lock:
                self._clients = [c for c in self._clients if c.websocket not in stale]
        return delivered

    def active_count(self) -> int:
        return len(self._clients)


ws_manager = WebSocketManager()
