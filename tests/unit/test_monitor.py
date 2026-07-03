"""Unit tests for the file monitor / watcher event handling."""

import queue

import pytest
from watchdog.events import FileDeletedEvent

from src.monitor import DocumentEventHandler


@pytest.fixture
def handler():
    return DocumentEventHandler(file_extensions=[".md", ".txt"], event_queue=queue.Queue())


class TestIsExcludedPath:
    """DocumentEventHandler.is_excluded_path is the shared exclusion check
    used by should_process_file (create/modify) and on_deleted."""

    @pytest.mark.unit
    def test_excludes_dot_git_paths(self, handler):
        assert handler.is_excluded_path("/vault/.git/index.lock") is True

    @pytest.mark.unit
    def test_excludes_hidden_dot_folders(self, handler):
        assert handler.is_excluded_path("/vault/.obsidian/workspace.json") is True

    @pytest.mark.unit
    def test_excludes_temp_files(self, handler):
        assert handler.is_excluded_path("/vault/~note.md") is True
        assert handler.is_excluded_path("/vault/._note.md") is True

    @pytest.mark.unit
    def test_allows_real_vault_files(self, handler):
        assert handler.is_excluded_path("/vault/notes/todo.md") is False


class TestOnDeleted:
    """Regression test: on_deleted must ignore the same hidden/dot paths
    that on_created/on_modified already ignore, so .git churn does not
    flood the indexing queue with spurious delete events."""

    @pytest.mark.unit
    def test_git_index_lock_deletion_is_not_queued(self, handler):
        event = FileDeletedEvent("/vault/.git/index.lock")
        handler.on_deleted(event)
        assert handler.event_queue.empty()

    @pytest.mark.unit
    def test_real_markdown_deletion_is_queued(self, handler):
        event = FileDeletedEvent("/vault/notes/todo.md")
        handler.on_deleted(event)
        assert not handler.event_queue.empty()
        event_type, path = handler.event_queue.get()
        assert event_type == "delete"
        assert path == "/vault/notes/todo.md"


class TestShouldProcessFileStillWorks:
    """Guard against regressing the existing create/modify behavior while
    refactoring the shared exclusion check out of should_process_file."""

    @pytest.mark.unit
    def test_rejects_git_paths(self, handler):
        assert handler.should_process_file("/vault/.git/index.lock") is False

    @pytest.mark.unit
    def test_rejects_wrong_extension(self, handler):
        assert handler.should_process_file("/vault/notes/image.png") is False

    @pytest.mark.unit
    def test_accepts_markdown_file(self, handler):
        assert handler.should_process_file("/vault/notes/todo.md") is True
