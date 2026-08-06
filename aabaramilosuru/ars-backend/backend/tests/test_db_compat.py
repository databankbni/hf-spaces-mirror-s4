"""Tests for utils.db_compat — graceful degradation on missing schema columns."""

import pytest

from utils.db_compat import insert_compat, missing_column_from_error


class _Err(Exception):
    def __init__(self, message, code="", details=""):
        super().__init__(message)
        self.code = code
        self.details = details


class _DummyTable:
    def __init__(self, failures_left=0):
        self.inserts = []
        self.failures_left = failures_left

    def insert(self, data):
        self.inserts.append(dict(data))
        return self

    def execute(self):
        if self.failures_left > 0:
            self.failures_left -= 1
            raise _Err(
                "Could not find the 'is_front_camera' column of "
                "'upload_sessions' in the schema cache",
                code="PGRST204",
            )
        return {"ok": True}


class _DummyClient:
    def __init__(self, failures_left=0):
        self._table = _DummyTable(failures_left)

    def table(self, name):
        return self._table


def test_missing_column_detects_postgres_42703():
    err = _Err("column videos.is_front_camera does not exist", code="42703")
    assert missing_column_from_error(err) == "is_front_camera"


def test_missing_column_detects_postgrest_pgrst204():
    err = _Err(
        "Could not find the 'is_front_camera' column of 'upload_sessions' "
        "in the schema cache",
        code="PGRST204",
    )
    assert missing_column_from_error(err) == "is_front_camera"


def test_missing_column_ignores_unrelated_errors():
    assert missing_column_from_error(_Err("connection reset")) is None
    assert missing_column_from_error(None) is None


def test_insert_compat_retries_without_missing_column():
    client = _DummyClient(failures_left=1)
    data = {"filename": "a.mp4", "is_front_camera": False}
    insert_compat(client, "upload_sessions", data)
    # First attempt kept the flag; retry dropped it.
    assert client._table.inserts[0] == {"filename": "a.mp4", "is_front_camera": False}
    assert client._table.inserts[1] == {"filename": "a.mp4"}


def test_insert_compat_succeeds_without_retry_when_column_exists():
    client = _DummyClient(failures_left=0)
    data = {"filename": "a.mp4", "is_front_camera": True}
    insert_compat(client, "upload_sessions", data)
    assert client._table.inserts == [{"filename": "a.mp4", "is_front_camera": True}]


def test_insert_compat_reraises_non_column_errors():
    client = _DummyClient(failures_left=0)
    client._table = _FailingTable()

    with pytest.raises(RuntimeError):
        insert_compat(client, "upload_sessions", {"filename": "a.mp4"})


class _FailingTable:
    def insert(self, data):
        return self

    def execute(self):
        raise RuntimeError("boom")
