"""Tests for core.play_manager — CRUD, ordering, rename, duplicates."""

import pytest

from core.exceptions import DuplicateName, PlayNotFound


class TestListPlays:
    def test_empty(self, play_manager):
        assert play_manager.list_plays() == []

    def test_sorted_by_order(self, play_manager):
        play_manager.create_play("c")
        play_manager.create_play("a")
        play_manager.create_play("b")
        plays = play_manager.list_plays()
        assert [p.name for p in plays] == ["c", "a", "b"]
        assert [p.order for p in plays] == [0, 1, 2]


class TestGetPlay:
    def test_success(self, play_manager):
        play_manager.create_play("dev")
        play = play_manager.get_play("dev")
        assert play.name == "dev"

    def test_not_found(self, play_manager):
        with pytest.raises(PlayNotFound):
            play_manager.get_play("nonexistent")


class TestCreatePlay:
    def test_creates_play(self, play_manager):
        play = play_manager.create_play("my-play")
        assert play.name == "my-play"
        assert play.order == 0

    def test_auto_increments_order(self, play_manager):
        play_manager.create_play("first")
        play = play_manager.create_play("second")
        assert play.order == 1

    def test_duplicate_raises(self, play_manager):
        play_manager.create_play("dup")
        with pytest.raises(DuplicateName):
            play_manager.create_play("dup")


class TestRenamePlay:
    def test_rename(self, play_manager):
        play_manager.create_play("old")
        play = play_manager.rename_play("old", "new")
        assert play.name == "new"
        # Old name should no longer exist
        with pytest.raises(PlayNotFound):
            play_manager.get_play("old")
        # New name should work
        assert play_manager.get_play("new").name == "new"

    def test_same_name_noop(self, play_manager):
        play_manager.create_play("same")
        play = play_manager.rename_play("same", "same")
        assert play.name == "same"

    def test_rename_to_existing_raises(self, play_manager):
        play_manager.create_play("keep")
        play_manager.create_play("conflict")
        with pytest.raises(DuplicateName):
            play_manager.rename_play("keep", "conflict")

    def test_rename_preserves_id(self, play_manager):
        original = play_manager.create_play("orig")
        renamed = play_manager.rename_play("orig", "renamed")
        assert renamed.id == original.id


class TestDeletePlay:
    def test_delete(self, play_manager):
        play_manager.create_play("doomed")
        play_manager.delete_play("doomed")
        with pytest.raises(PlayNotFound):
            play_manager.get_play("doomed")

    def test_delete_not_found(self, play_manager):
        with pytest.raises(PlayNotFound):
            play_manager.delete_play("ghost")


class TestReorderPlays:
    def test_reorder(self, play_manager):
        play_manager.create_play("a")
        play_manager.create_play("b")
        play_manager.create_play("c")
        result = play_manager.reorder_plays(["c", "a", "b"])
        assert [p.name for p in result] == ["c", "a", "b"]
        assert [p.order for p in result] == [0, 1, 2]

    def test_reorder_not_found(self, play_manager):
        play_manager.create_play("exists")
        with pytest.raises(PlayNotFound):
            play_manager.reorder_plays(["exists", "ghost"])
