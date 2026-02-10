"""Tests for the All Scenes grid view widget.

The widget is a GTK Template class, so we mock the gi.repository layer to test
the logic (populate, update_scene_state, signal emission, card building)
without requiring a display server.
"""

import sys
from unittest.mock import MagicMock

from core.models import Play, Scene, SceneState


class _FakeGtkBox:
    """Stand-in for Gtk.Box so PodiumAllScenesView has a real (non-Mock) base."""

    def __init__(self, **kwargs):
        pass


def _setup_gi_mocks():
    """Install mock gi modules so dashboard.all_scenes_view can be imported."""
    gi = MagicMock()
    gi_repo = MagicMock()
    # Template decorator → passthrough; Template.Child → None placeholder
    gi_repo.Gtk.Template = lambda **kw: lambda cls: cls
    gi_repo.Gtk.Template.Child = lambda: None
    # Use a real class for the base so __new__/__setattr__ work normally
    gi_repo.Gtk.Box = _FakeGtkBox
    gi_repo.Gtk.Orientation.VERTICAL = 0
    gi_repo.Gtk.Orientation.HORIZONTAL = 1
    gi_repo.Gtk.Align.START = 1
    gi_repo.GObject.SignalFlags.RUN_FIRST = 1
    sys.modules.update({"gi": gi, "gi.repository": gi_repo})
    return gi_repo


# Import once — mocks persist in sys.modules for the test session.
_gi_repo = _setup_gi_mocks()

import importlib  # noqa: E402

if "dashboard.all_scenes_view" in sys.modules:
    import dashboard.all_scenes_view as _mod

    importlib.reload(_mod)
else:
    import dashboard.all_scenes_view as _mod

# Now swap Gtk.Box back to MagicMock so _make_card() creates mock widgets.
_gi_repo.Gtk.Box = MagicMock
_gi_repo.Gtk.Frame = MagicMock
_gi_repo.Gtk.FlowBoxChild = MagicMock
_gi_repo.Gtk.Image = MagicMock
_gi_repo.Gtk.Label = MagicMock

_STATE_ICONS = _mod._STATE_ICONS
_STATE_CSS = _mod._STATE_CSS
_View = _mod.PodiumAllScenesView


def _make_scene(
    name: str,
    scene_id: str = "",
    play_id: str = "",
    state: SceneState = SceneState.STOPPED,
    icon: str = "computer-symbolic",
) -> Scene:
    return Scene(
        name=name,
        id=scene_id or f"id-{name}",
        play_id=play_id,
        state=state,
        image="ubuntu:24.04",
        icon=icon,
    )


def _make_play(name: str, play_id: str = "") -> Play:
    return Play(name=name, id=play_id or f"id-{name}")


def _make_view():
    """Create a PodiumAllScenesView with mocked GTK children."""
    view = _View.__new__(_View)
    view.flow_box = MagicMock()
    view.empty_page = MagicMock()
    view._manager = None
    view._cards = {}
    view.flow_box.get_first_child.return_value = None
    return view


def _view_with_card():
    """Create a view with one pre-registered card."""
    view = _make_view()
    icon = MagicMock()
    label = MagicMock()
    view._cards = {
        "scene-1": {"child": MagicMock(), "icon": icon, "state_label": label},
    }
    return view, icon, label


# ── State Icon Mapping ──────────────────────────────────────────────────


class TestStateIconMapping:
    def test_all_states_have_icons(self):
        for state in SceneState:
            assert state in _STATE_ICONS, f"Missing icon for {state}"

    def test_all_icons_are_symbolic(self):
        for state, icon in _STATE_ICONS.items():
            assert icon.endswith("-symbolic"), f"Icon for {state} should be symbolic: {icon}"

    def test_stopped_uses_stop_icon(self):
        assert "stop" in _STATE_ICONS[SceneState.STOPPED]

    def test_running_uses_start_icon(self):
        assert "start" in _STATE_ICONS[SceneState.RUNNING]

    def test_error_uses_error_icon(self):
        assert "error" in _STATE_ICONS[SceneState.ERROR]

    def test_loading_icon_for_starting(self):
        assert "loading" in _STATE_ICONS[SceneState.STARTING]

    def test_loading_icon_for_stopping(self):
        assert "loading" in _STATE_ICONS[SceneState.STOPPING]


# ── State CSS Mapping ───────────────────────────────────────────────────


class TestStateCSSMapping:
    def test_running_has_success_class(self):
        assert _STATE_CSS[SceneState.RUNNING] == "success"

    def test_error_has_error_class(self):
        assert _STATE_CSS[SceneState.ERROR] == "error"

    def test_transitional_states_have_accent(self):
        for state in (SceneState.STARTING, SceneState.STOPPING, SceneState.UPDATING):
            assert _STATE_CSS[state] == "accent", f"{state} should use accent"

    def test_stopped_has_no_css_class(self):
        assert SceneState.STOPPED not in _STATE_CSS


# ── Populate ────────────────────────────────────────────────────────────


class TestPopulate:
    def test_empty_scenes_shows_empty_page(self):
        view = _make_view()
        view.populate([], [])

        view.flow_box.set_visible.assert_called_with(False)
        view.empty_page.set_visible.assert_called_with(True)

    def test_with_scenes_hides_empty_page(self):
        view = _make_view()
        view.populate([_make_scene("A"), _make_scene("B")], [])

        view.flow_box.set_visible.assert_called_with(True)
        view.empty_page.set_visible.assert_called_with(False)

    def test_appends_one_card_per_scene(self):
        view = _make_view()
        view.populate([_make_scene("A"), _make_scene("B"), _make_scene("C")], [])

        assert view.flow_box.append.call_count == 3

    def test_cards_dict_tracks_all_scenes(self):
        view = _make_view()
        view.populate([_make_scene("X", scene_id="x1"), _make_scene("Y", scene_id="y2")], [])

        assert "x1" in view._cards
        assert "y2" in view._cards

    def test_scenes_sorted_alphabetically(self):
        view = _make_view()
        appended_ids = []
        view.flow_box.append = lambda card: appended_ids.append(getattr(card, "scene_id", "?"))

        view.populate(
            [_make_scene("Zulu"), _make_scene("Alpha"), _make_scene("Mike")],
            [],
        )

        assert appended_ids == ["id-Alpha", "id-Mike", "id-Zulu"]

    def test_case_insensitive_sort(self):
        view = _make_view()
        appended_ids = []
        view.flow_box.append = lambda card: appended_ids.append(getattr(card, "scene_id", "?"))

        view.populate(
            [_make_scene("beta"), _make_scene("Alpha"), _make_scene("gamma")],
            [],
        )

        assert appended_ids == ["id-Alpha", "id-beta", "id-gamma"]

    def test_repopulate_clears_previous_cards(self):
        view = _make_view()

        view.populate([_make_scene("Old")], [])
        assert len(view._cards) == 1

        view.populate([_make_scene("New1"), _make_scene("New2")], [])
        assert len(view._cards) == 2
        assert "id-Old" not in view._cards

    def test_removes_existing_flow_box_children(self):
        view = _make_view()
        existing = MagicMock()
        view.flow_box.get_first_child.side_effect = [existing, None]

        view.populate([], [])

        view.flow_box.remove.assert_called_once_with(existing)

    def test_card_has_scene_id(self):
        view = _make_view()
        appended = []
        view.flow_box.append = lambda card: appended.append(card)

        view.populate([_make_scene("Test", scene_id="abc-123")], [])

        assert len(appended) == 1
        assert appended[0].scene_id == "abc-123"

    def test_card_data_has_required_keys(self):
        view = _make_view()
        view.populate([_make_scene("S", scene_id="s1")], [])

        card_data = view._cards["s1"]
        assert "icon" in card_data
        assert "state_label" in card_data
        assert "child" in card_data


# ── Update Scene State ──────────────────────────────────────────────────


class TestUpdateSceneState:
    def test_updates_icon_for_running(self):
        view, icon, _ = _view_with_card()
        view.update_scene_state("scene-1", SceneState.RUNNING)

        icon.set_from_icon_name.assert_called_once()
        assert "start" in icon.set_from_icon_name.call_args[0][0]

    def test_updates_label_text(self):
        view, _, label = _view_with_card()
        view.update_scene_state("scene-1", SceneState.RUNNING)

        label.set_label.assert_called_once_with("Running")

    def test_adds_success_css_for_running(self):
        view, _, label = _view_with_card()
        view.update_scene_state("scene-1", SceneState.RUNNING)

        label.add_css_class.assert_called_once_with("success")

    def test_adds_error_css_for_error(self):
        view, _, label = _view_with_card()
        view.update_scene_state("scene-1", SceneState.ERROR)

        label.add_css_class.assert_called_once_with("error")

    def test_adds_accent_css_for_starting(self):
        view, _, label = _view_with_card()
        view.update_scene_state("scene-1", SceneState.STARTING)

        label.add_css_class.assert_called_once_with("accent")

    def test_removes_all_state_css_classes(self):
        view, _, label = _view_with_card()
        view.update_scene_state("scene-1", SceneState.STOPPED)

        removed = [c[0][0] for c in label.remove_css_class.call_args_list]
        assert "success" in removed
        assert "accent" in removed
        assert "error" in removed

    def test_stopped_adds_no_css(self):
        view, _, label = _view_with_card()
        view.update_scene_state("scene-1", SceneState.STOPPED)

        label.add_css_class.assert_not_called()

    def test_unknown_scene_id_is_noop(self):
        view, icon, label = _view_with_card()
        view.update_scene_state("nonexistent", SceneState.RUNNING)

        icon.set_from_icon_name.assert_not_called()
        label.set_label.assert_not_called()

    def test_label_matches_state_for_all_states(self):
        for state in SceneState:
            view, _, label = _view_with_card()
            view.update_scene_state("scene-1", state)
            label.set_label.assert_called_once_with(state.value.capitalize())


# ── Signal Emission ─────────────────────────────────────────────────────


class TestOnChildActivated:
    def test_emits_scene_activated_signal(self):
        view = _View.__new__(_View)
        view.emit = MagicMock()

        child = MagicMock()
        child.scene_id = "test-scene-123"

        view._on_child_activated(MagicMock(), child)

        view.emit.assert_called_once_with("scene-activated", "test-scene-123")

    def test_no_emission_without_scene_id(self):
        view = _View.__new__(_View)
        view.emit = MagicMock()

        child = MagicMock(spec=[])  # no scene_id attribute

        view._on_child_activated(MagicMock(), child)

        view.emit.assert_not_called()
