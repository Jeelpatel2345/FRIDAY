
from typing import Any


class ServiceContainer:

    def __init__(self):
        self._services: dict[str, Any] = {}

    def register(self, name: str, service: Any) -> None:
        if not name.strip():
            raise ValueError("Service name cannot be empty.")

        if name in self._services:
            raise ValueError(f"Service already registered: {name}")

        self._services[name] = service

    def get(self, name: str) -> Any:
        if name not in self._services:
            raise KeyError(f"Service not found: {name}")

        return self._services[name]

    def has(self, name: str) -> bool:
        return name in self._services

    def remove(self, name: str) -> None:
        self._services.pop(name, None)

    def list_services(self) -> list[str]:
        return list(self._services.keys())
