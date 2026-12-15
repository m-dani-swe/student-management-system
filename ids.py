"""Remembers every ID ever given out, so a deleted ID is never handed to someone new."""

import json
import os

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "used_ids.json")


def _load():
    if not os.path.exists(FILE):
        return {}
    with open(FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def was_used(kind, number):
    return number in _load().get(kind, [])


def mark_used(kind, number):
    data = _load()
    data[kind] = sorted(set(data.get(kind, [])) | {number})
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE, "w", encoding="utf-8") as file:
        json.dump(data, file)


def next_free(kind, existing_ids):
    """The next number that no current or deleted record has ever had."""
    used = set(_load().get(kind, [])) | set(existing_ids)
    number = max(used, default=0) + 1
    mark_used(kind, number)
    return number
