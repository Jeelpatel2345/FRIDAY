from app.automation.application_discovery import (
    WindowsApplicationDiscovery,
)
from app.automation.application_index import ApplicationIndex
from app.automation.default_applications import (
    create_default_application_registry,
)
from app.automation.application_resolver import ApplicationResolver
from app.automation.catalog_service import ApplicationCatalogService

def create_catalog(start_menu_directory):
    discovery = WindowsApplicationDiscovery(
        start_menu_directories=[start_menu_directory]
    )

    index = ApplicationIndex(discovery)

    registry = create_default_application_registry()

    resolver = ApplicationResolver(
        registry=registry,
        index=index,
    )

    catalog = ApplicationCatalogService(
        registry=registry,
        index=index,
        resolver=resolver,
    )

    return discovery, index, resolver, catalog


def test_full_application_discovery_pipeline(tmp_path):
    (tmp_path / "Regression Editor.lnk").touch()
    (tmp_path / "Regression Browser.lnk").touch()

    discovery, index, resolver, catalog = create_catalog(tmp_path)

    discovered_count = catalog.refresh()

    assert discovered_count == 2

    applications = catalog.list_applications()

    assert len(applications) == 2

    names = {application.display_name for application in applications}

    assert names == {
        "Regression Editor",
        "Regression Browser",
    }

    resolved = catalog.resolve("Regression Editor")

    assert resolved is not None
    assert resolved.display_name == "Regression Editor"


def test_application_catalog_refresh_updates_discovered_apps(tmp_path):
    old_shortcut = tmp_path / "Old Editor.lnk"
    old_shortcut.touch()

    discovery, index, resolver, catalog = create_catalog(tmp_path)

    assert catalog.refresh() == 1
    assert catalog.resolve("Old Editor") is not None

    old_shortcut.unlink()

    new_shortcut = tmp_path / "New Editor.lnk"
    new_shortcut.touch()

    assert catalog.refresh() == 1

    assert catalog.resolve("Old Editor") is None

    new_application = catalog.resolve("New Editor")

    assert new_application is not None
    assert new_application.display_name == "New Editor"

    applications = catalog.list_applications()

    assert len(applications) == 1
    assert applications[0].display_name == "New Editor"


def test_application_catalog_resolves_names_case_insensitively(tmp_path):
    shortcut = tmp_path / "Regression Editor.lnk"
    shortcut.touch()

    discovery, index, resolver, catalog = create_catalog(tmp_path)

    catalog.refresh()

    resolved = catalog.resolve("  regression EDITOR  ")

    assert resolved is not None
    assert resolved.display_name == "Regression Editor"


def test_application_catalog_returns_empty_after_directory_is_cleared(
    tmp_path,
):
    (tmp_path / "Temporary Editor.lnk").touch()

    discovery, index, resolver, catalog = create_catalog(tmp_path)

    assert catalog.refresh() == 1

    for shortcut in tmp_path.glob("*.lnk"):
        shortcut.unlink()

    assert catalog.refresh() == 0
    assert catalog.list_applications() == ()
    assert catalog.resolve("Temporary Editor") is None
