
from unittest.mock import Mock

from app.automation.catalog_service import ApplicationCatalogService


def test_refresh_delegates_to_resolver():
    resolver = Mock()
    resolver.refresh.return_value = 5

    service = ApplicationCatalogService(
        registry=Mock(),
        resolver=resolver,
    )

    assert service.refresh() == 5
    resolver.refresh.assert_called_once_with()


def test_refresh_if_stale_delegates_to_resolver():
    resolver = Mock()
    resolver.refresh_if_stale.return_value = 3

    service = ApplicationCatalogService(
        registry=Mock(),
        resolver=resolver,
    )

    assert service.refresh_if_stale() == 3
    resolver.refresh_if_stale.assert_called_once_with()


def test_refresh_returns_zero_without_resolver():
    service = ApplicationCatalogService(registry=Mock())

    assert service.refresh() == 0
    assert service.refresh_if_stale() == 0


def test_resolve_delegates_to_resolver():
    resolver = Mock()
    expected_application = object()
    resolver.resolve.return_value = expected_application

    service = ApplicationCatalogService(
        registry=Mock(),
        resolver=resolver,
    )

    result = service.resolve("Spotify")

    assert result is expected_application
    resolver.resolve.assert_called_once_with("Spotify")


def test_resolve_uses_registry_without_resolver():
    registry = Mock()
    expected_application = object()
    registry.resolve.return_value = expected_application

    service = ApplicationCatalogService(registry=registry)

    result = service.resolve("Notepad")

    assert result is expected_application
    registry.resolve.assert_called_once_with("Notepad")


def test_resolve_rejects_invalid_names():
    registry = Mock()
    service = ApplicationCatalogService(registry=registry)

    assert service.resolve("") is None
    assert service.resolve("   ") is None
    assert service.resolve(None) is None

    registry.resolve.assert_not_called()


def test_list_applications_returns_discovered_applications():
    index = Mock()
    expected_applications = (object(), object())
    index.list_applications.return_value = expected_applications

    service = ApplicationCatalogService(
        registry=Mock(),
        index=index,
    )

    assert service.list_applications() == expected_applications
    index.list_applications.assert_called_once_with()


def test_list_applications_returns_empty_without_index():
    service = ApplicationCatalogService(registry=Mock())

    assert service.list_applications() == ()
