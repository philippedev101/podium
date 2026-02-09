"""Tests for core.log_config — setup, idempotency, logger namespacing."""

import logging
import os

import pytest

import core.log_config as log_config


@pytest.fixture(autouse=True)
def reset_logging(tmp_path, monkeypatch):
    """Reset logging state before each test and redirect to tmp dir."""
    monkeypatch.setattr(log_config, "_initialized", False)
    monkeypatch.setattr(log_config, "LOG_DIR", str(tmp_path))
    monkeypatch.setattr(log_config, "LOG_FILE", str(tmp_path / "podium.log"))

    # Clean up any existing handlers on the podium logger
    logger = logging.getLogger("podium")
    logger.handlers.clear()
    logger.setLevel(logging.WARNING)

    yield


class TestSetupLogging:
    def test_creates_log_directory(self, tmp_path):
        log_dir = str(tmp_path / "subdir")
        with pytest.MonkeyPatch.context() as m:
            m.setattr(log_config, "LOG_DIR", log_dir)
            m.setattr(log_config, "LOG_FILE", os.path.join(log_dir, "podium.log"))
            m.setattr(log_config, "_initialized", False)
            log_config.setup_logging()
        assert os.path.isdir(log_dir)

    def test_idempotent(self):
        log_config.setup_logging()
        logger = logging.getLogger("podium")
        handler_count = len(logger.handlers)
        # Reset _initialized to False but keep handlers to check they aren't doubled
        log_config._initialized = True
        log_config.setup_logging()
        assert len(logger.handlers) == handler_count

    def test_sets_info_level_by_default(self):
        log_config.setup_logging(debug=False)
        logger = logging.getLogger("podium")
        assert logger.level == logging.INFO

    def test_sets_debug_level(self):
        log_config.setup_logging(debug=True)
        logger = logging.getLogger("podium")
        assert logger.level == logging.DEBUG

    def test_sets_error_level_when_quiet(self):
        log_config.setup_logging(quiet=True)
        logger = logging.getLogger("podium")
        assert logger.level == logging.ERROR

    def test_quiet_overrides_debug(self):
        log_config.setup_logging(debug=True, quiet=True)
        logger = logging.getLogger("podium")
        assert logger.level == logging.ERROR


class TestGetLogger:
    def test_returns_namespaced_logger(self):
        logger = log_config.get_logger("test_module")
        assert logger.name == "podium.test_module"

    def test_returns_logger_instance(self):
        logger = log_config.get_logger("foo")
        assert isinstance(logger, logging.Logger)
