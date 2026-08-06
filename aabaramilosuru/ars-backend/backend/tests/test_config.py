"""
Configuration tests
"""

import os

import pytest

from config import get_config, get_required_env


def test_get_required_env_returns_value(monkeypatch):
    monkeypatch.setenv("TEST_CFG_VAR", "hello")
    assert get_required_env("TEST_CFG_VAR") == "hello"


def test_get_required_env_default_in_development(monkeypatch):
    monkeypatch.delenv("TEST_CFG_VAR", raising=False)
    monkeypatch.setenv("FLASK_ENV", "development")
    assert get_required_env("TEST_CFG_VAR", "fallback") == "fallback"


def test_get_required_env_raises_in_production(monkeypatch):
    monkeypatch.delenv("TEST_CFG_VAR", raising=False)
    monkeypatch.setenv("FLASK_ENV", "production")
    with pytest.raises(ValueError):
        get_required_env("TEST_CFG_VAR")


def test_get_required_env_production_with_default(monkeypatch):
    monkeypatch.delenv("TEST_CFG_VAR", raising=False)
    monkeypatch.setenv("FLASK_ENV", "production")
    assert get_required_env("TEST_CFG_VAR", "safe-default") == "safe-default"


def test_config_selection_by_env(monkeypatch):
    monkeypatch.setenv("FLASK_ENV", "testing")
    cfg = get_config()
    assert cfg.TESTING is True


def test_config_default_is_development(monkeypatch):
    monkeypatch.delenv("FLASK_ENV", raising=False)
    cfg = get_config()
    assert cfg.DEBUG is True
