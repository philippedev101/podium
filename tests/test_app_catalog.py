"""Tests for the built-in application catalog."""

from core.app_catalog import (
    CATALOG,
    CatalogEntry,
    get_catalog_entry,
    list_categories,
    search_catalog,
)
from core.models import AppSource


class TestSearchCatalog:
    """Tests for search_catalog()."""

    def test_no_filters_returns_all(self):
        results = search_catalog()
        assert results == CATALOG

    def test_search_by_name(self):
        results = search_catalog(query="fire")
        assert any(e.id == "firefox" for e in results)

    def test_search_by_description(self):
        results = search_catalog(query="vector graphics")
        assert any(e.id == "inkscape" for e in results)

    def test_search_by_id(self):
        results = search_catalog(query="chromium")
        assert any(e.id == "chromium-browser" for e in results)

    def test_search_case_insensitive(self):
        results = search_catalog(query="GIMP")
        assert any(e.id == "gimp" for e in results)

    def test_search_no_match(self):
        results = search_catalog(query="zzz_no_such_app_zzz")
        assert results == []

    def test_source_filter_apt(self):
        results = search_catalog(source_filter=AppSource.APT)
        assert all(e.source == AppSource.APT for e in results)
        assert len(results) > 0

    def test_source_filter_flatpak(self):
        results = search_catalog(source_filter=AppSource.FLATPAK)
        assert all(e.source == AppSource.FLATPAK for e in results)
        assert len(results) > 0

    def test_category_filter(self):
        results = search_catalog(category_filter="browser")
        assert all("browser" in e.categories for e in results)
        assert len(results) >= 2  # At least Firefox and Chromium

    def test_category_filter_case_insensitive(self):
        results = search_catalog(category_filter="Browser")
        assert len(results) >= 2

    def test_combined_query_and_category(self):
        results = search_catalog(query="fire", category_filter="browser")
        assert len(results) == 1
        assert results[0].id == "firefox"

    def test_combined_query_and_source(self):
        results = search_catalog(query="blender", source_filter=AppSource.FLATPAK)
        assert len(results) == 1
        assert results[0].id == "org.blender.Blender"

    def test_combined_source_and_category(self):
        results = search_catalog(source_filter=AppSource.FLATPAK, category_filter="media")
        assert any(e.id == "com.obsproject.Studio" for e in results)

    def test_all_filters(self):
        results = search_catalog(
            query="obs",
            source_filter=AppSource.FLATPAK,
            category_filter="media",
        )
        assert len(results) == 1
        assert results[0].id == "com.obsproject.Studio"


class TestGetCatalogEntry:
    """Tests for get_catalog_entry()."""

    def test_existing_entry(self):
        entry = get_catalog_entry("firefox")
        assert entry is not None
        assert entry.name == "Firefox"
        assert entry.source == AppSource.APT

    def test_flatpak_entry(self):
        entry = get_catalog_entry("com.visualstudio.code")
        assert entry is not None
        assert entry.source == AppSource.FLATPAK
        assert entry.flatpak_id == "com.visualstudio.code"

    def test_missing_entry(self):
        assert get_catalog_entry("nonexistent_app") is None


class TestListCategories:
    """Tests for list_categories()."""

    def test_returns_sorted(self):
        cats = list_categories()
        assert cats == sorted(cats)

    def test_no_duplicates(self):
        cats = list_categories()
        assert len(cats) == len(set(cats))

    def test_known_categories_present(self):
        cats = list_categories()
        for expected in ["browser", "editor", "development", "media", "office"]:
            assert expected in cats

    def test_all_categories_from_catalog(self):
        """Every category mentioned in any entry appears in list_categories()."""
        cats = set(list_categories())
        for entry in CATALOG:
            for cat in entry.categories:
                assert cat in cats


class TestCatalogData:
    """Tests for the CATALOG data itself."""

    def test_catalog_not_empty(self):
        assert len(CATALOG) > 0

    def test_all_entries_have_required_fields(self):
        for entry in CATALOG:
            assert entry.id
            assert entry.name
            assert entry.description
            assert entry.icon

    def test_unique_ids(self):
        ids = [e.id for e in CATALOG]
        assert len(ids) == len(set(ids))

    def test_flatpak_entries_have_flatpak_id(self):
        for entry in CATALOG:
            if entry.source == AppSource.FLATPAK:
                assert entry.flatpak_id, f"{entry.id} is FLATPAK but has no flatpak_id"

    def test_all_entries_have_categories(self):
        for entry in CATALOG:
            assert len(entry.categories) > 0, f"{entry.id} has no categories"

    def test_catalog_entry_dataclass(self):
        entry = CatalogEntry(
            id="test",
            name="Test App",
            description="A test app",
        )
        assert entry.icon == "application-x-executable"
        assert entry.source == AppSource.APT
        assert entry.flatpak_id == ""
        assert entry.categories == []
