"""The SQLite database: connection, tables and a one-time import of the old JSON files."""

import json
import os
import sqlite3

from flask import g

from sections import PAGES

BASE = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.environ.get("STUDENT_DB") or os.path.join(BASE, "school.db")

STUDENT_TEXT = ["name", "first_name", "last_name", "gender", "dob", "blood_group", "religion",
                "class_name", "section", "roll", "email", "phone", "bio", "photo"]
TEACHER_TEXT = ["first_name", "last_name", "gender", "dob", "subject", "qualification",
                "class_name", "joining_date", "email", "phone", "address", "bio", "photo"]
COLUMNS = {
    "students": STUDENT_TEXT + ["marks"],
    "teachers": TEACHER_TEXT,
    **{page: [f["name"] for f in fields] for page, (_, fields) in PAGES.items()},
}


def q(name):
    """Quote a table or column name. Names only ever come from this code, never from users."""
    return '"' + name + '"'


def connect():
    conn = sqlite3.connect(DB_FILE, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def get_db():
    """One connection per web request."""
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(error=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def rows(sql, args=()):
    return [dict(r) for r in get_db().execute(sql, args).fetchall()]


def one(sql, args=()):
    found = get_db().execute(sql, args).fetchone()
    return dict(found) if found else None


def run(sql, args=()):
    conn = get_db()
    cursor = conn.execute(sql, args)
    conn.commit()
    return cursor


def insert(table, values):
    """Add a row and return its new ID. Only known columns are stored."""
    cols = [c for c in COLUMNS[table] + ["id"] if c in values and values[c] is not None]
    marks = ",".join("?" for _ in cols)
    sql = f"INSERT INTO {q(table)} ({','.join(q(c) for c in cols)}) VALUES ({marks})"
    return run(sql, [values[c] for c in cols]).lastrowid


def update(table, row_id, values):
    cols = [c for c in COLUMNS[table] if c in values]
    sets = ",".join(f"{q(c)}=?" for c in cols)
    run(f"UPDATE {q(table)} SET {sets} WHERE id=?", [values[c] for c in cols] + [row_id])


def delete(table, row_id):
    run(f"DELETE FROM {q(table)} WHERE id=?", (row_id,))


# ---------- Tables ----------

def table_sql(name, text_columns, extra=""):
    cols = "".join(f", {q(c)} TEXT NOT NULL DEFAULT ''" for c in text_columns)
    return f"CREATE TABLE IF NOT EXISTS {q(name)} (id INTEGER PRIMARY KEY AUTOINCREMENT{cols}{extra})"


def create_tables(conn):
    """AUTOINCREMENT means a deleted ID is never given to a new row."""
    conn.execute(table_sql("students", STUDENT_TEXT, ", marks REAL NOT NULL DEFAULT 0"))
    conn.execute(table_sql("teachers", TEACHER_TEXT))
    for page, (_, fields) in PAGES.items():
        conn.execute(table_sql(page, [f["name"] for f in fields]))
        if any(f["name"] == "student" for f in fields):
            conn.execute(f"CREATE INDEX IF NOT EXISTS {q('idx_' + page + '_student')} "
                         f"ON {q(page)} (\"student\")")
    conn.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, hash TEXT NOT NULL, "
                 "role TEXT NOT NULL, link INTEGER, must_change INTEGER NOT NULL DEFAULT 0, "
                 "email TEXT NOT NULL DEFAULT '')")
    if "email" not in {row["name"] for row in conn.execute("PRAGMA table_info(users)")}:
        conn.execute("ALTER TABLE users ADD COLUMN email TEXT NOT NULL DEFAULT ''")  # older databases
    conn.execute("CREATE TABLE IF NOT EXISTS reset_tokens (token_hash TEXT PRIMARY KEY, "
                 "username TEXT NOT NULL, expires REAL NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS used_ids (kind TEXT, number INTEGER, PRIMARY KEY (kind, number))")
    conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")

    # A field added to sections.py later becomes a new column automatically
    for table, wanted in COLUMNS.items():
        have = {row["name"] for row in conn.execute(f"PRAGMA table_info({q(table)})")}
        for column in wanted:
            if column not in have:
                conn.execute(f"ALTER TABLE {q(table)} ADD COLUMN {q(column)} TEXT NOT NULL DEFAULT ''")
    conn.commit()


# ---------- One-time import of the old JSON files ----------

def read_json(name):
    path = os.path.join(BASE, name)
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def bump_sequence(conn, table, number):
    """Make sure new IDs start after every ID the old app ever used."""
    if conn.execute("UPDATE sqlite_sequence SET seq=MAX(seq, ?) WHERE name=?", (number, table)).rowcount == 0:
        conn.execute("INSERT INTO sqlite_sequence (name, seq) VALUES (?, ?)", (table, number))


def import_json(conn):
    """Copy students.json, teachers.json, users.json and data/*.json into the database."""
    def copy_rows(table, records):
        cols = COLUMNS[table]
        for record in records:
            have = [c for c in cols if c in record and record[c] is not None] + ["id"]
            values = [record[c] for c in have if c != "id"] + [record["id"]]
            conn.execute(f"INSERT OR IGNORE INTO {q(table)} ({','.join(q(c) for c in have)}) "
                         f"VALUES ({','.join('?' for _ in have)})",
                         [str(v) if c in COLUMNS[table] and c != "marks" and not isinstance(v, str) else v
                          for c, v in zip(have, values)])

    copy_rows("students", read_json("students.json") or [])
    copy_rows("teachers", read_json("teachers.json") or [])
    for page in PAGES:
        copy_rows(page, read_json(os.path.join("data", page + ".json")) or [])

    for name, value in (read_json("users.json") or {}).items():
        if isinstance(value, str):  # the very first version stored only the password hash
            value = {"hash": value, "role": "admin"}
        conn.execute("INSERT OR IGNORE INTO users (username, hash, role, link, must_change) VALUES (?,?,?,?,?)",
                     (name, value["hash"], value.get("role", "admin"), value.get("link"),
                      int(bool(value.get("must_change")))))

    used = read_json(os.path.join("data", "used_ids.json")) or {}
    for kind, numbers in used.items():
        table = kind[len("section_"):] if kind.startswith("section_") else kind
        for number in numbers:
            conn.execute("INSERT OR IGNORE INTO used_ids VALUES (?,?)", (kind, number))
            bump_sequence(conn, table, number)
    for table in ["students", "teachers", *PAGES]:  # also cover IDs that are still in use
        top = conn.execute(f"SELECT MAX(id) FROM {q(table)}").fetchone()[0]
        if top:
            bump_sequence(conn, table, top)
    conn.commit()


def init_db():
    conn = connect()
    create_tables(conn)
    if not conn.execute("SELECT 1 FROM meta WHERE key='json_imported'").fetchone():
        import_json(conn)
        conn.execute("INSERT INTO meta VALUES ('json_imported', '1')")
        conn.commit()
    conn.close()
