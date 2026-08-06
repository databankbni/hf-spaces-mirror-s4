"""
DB compatibility helpers.

Some columns (e.g. `is_front_camera`) were added to the application code
before the live Supabase schema was migrated. Inserting a row that includes
a missing column makes PostgREST return a 42703 "column ... does not exist"
error, which surfaced as "Upload failed" and dumped the video into drafts.

These helpers degrade gracefully: they retry the insert without the missing
column(s) so uploads keep working even before the migration is applied, and
start storing the column as soon as it exists.
"""

import re
import logging

logger = logging.getLogger(__name__)

# Postgres passthrough: "column videos.is_front_camera does not exist" (42703)
_DOES_NOT_EXIST_RE = re.compile(
    r"column\s+(?:\w+\.)?(\w+)\s+does not exist", re.IGNORECASE
)
# PostgREST schema-cache: "Could not find the 'is_front_camera' column of
# 'upload_sessions' in the schema cache" (PGRST204)
_COULD_NOT_FIND_RE = re.compile(r"could not find the '([^']+)' column", re.IGNORECASE)


def missing_column_from_error(exc):
    """Return the missing column name from a Postgres/PostgREST error, or None."""
    if exc is None:
        return None
    msg = str(exc)
    details = str(getattr(exc, "details", "") or "")
    code = str(getattr(exc, "code", "") or "")

    text = (msg + " " + details).lower()
    if (
        "42703" not in code
        and "PGRST204" not in code
        and "does not exist" not in text
        and "could not find" not in text
    ):
        return None

    for pattern in (_DOES_NOT_EXIST_RE, _COULD_NOT_FIND_RE):
        m = pattern.search(msg) or pattern.search(details)
        if m:
            return m.group(1)
    return None


def insert_compat(client, table, data):
    """
    Insert `data` into `table`, retrying once per column that is missing
    from the live schema. Returns the PostgREST response object (or None
    for the dummy client used in local development).
    """
    current = dict(data)
    while True:
        try:
            return client.table(table).insert(current).execute()
        except Exception as e:
            column = missing_column_from_error(e)
            if column is None or column not in current:
                raise
            logger.warning(
                "Column '%s.%s' missing from live schema — retrying insert "
                "without it (run the is_front_camera migration to persist it).",
                table,
                column,
            )
            current.pop(column)
