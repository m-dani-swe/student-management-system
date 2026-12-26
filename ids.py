"""Remembers the IDs of deleted rows, so a typed ID can never be reused either.

IDs the program creates itself never repeat, because the tables use AUTOINCREMENT.
"""

from db import one, run


def was_used(kind, number):
    return one("SELECT 1 AS found FROM used_ids WHERE kind=? AND number=?", (kind, number)) is not None


def mark_used(kind, number):
    run("INSERT OR IGNORE INTO used_ids VALUES (?, ?)", (kind, number))
