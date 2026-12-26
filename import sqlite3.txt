import sqlite3
from werkzeug.security import generate_password_hash

db = sqlite3.connect("school.db")
print("Accounts:", [row[0] for row in db.execute("select username from users")])
name = input("Username to reset: ").strip()
new = input("New password (8+ characters): ")

if len(new) < 8:
    print("That password is too short.")
elif db.execute("select 1 from users where username=?", (name,)).fetchone() is None:
    print("No account with that username.")
else:
    db.execute("update users set hash=?, must_change=0 where username=?",
               (generate_password_hash(new), name))
    db.commit()
    print("Done. You can log in now.")