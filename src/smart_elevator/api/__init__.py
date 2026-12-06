"""Decoupled FastAPI gateway and remote allocator client adapter."""

from smart_elevator.api.app import app, create_app
from smart_elevator.api.client import RemoteAllocatorClient
from smart_elevator.api.schemas import RemoteAllocatorError
from smart_elevator.api.sessions import SessionManager

__all__ = [
    "RemoteAllocatorClient",
    "RemoteAllocatorError",
    "SessionManager",
    "app",
    "create_app",
]
