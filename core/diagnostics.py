import os
import sys
import sqlite3
import platform
import shutil
from pathlib import Path

print("===== AURA SYSTEM CHECK =====")
print("Python:", sys.version.split()[0])
print("Architecture:", platform.machine())
print("Android/OS:", platform.platform())
print("Home:", Path.home())
print("Free disk space:", round(shutil.disk_usage(Path.home()).free / (1024**3), 2), "GB")
print("SQLite:", sqlite3.sqlite_version)

for command in ("node", "git", "termux-speech-to-text", "termux-tts-speak"):
    print(f"{command}:", shutil.which(command) or "NOT FOUND")

os.umask(0o077)
db = Path(__file__).resolve().parent.parent / "memory" / "aura.db"
db.parent.mkdir(parents=True, exist_ok=True)
with sqlite3.connect(db) as conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

print("Database:", db)
print("Database status: OK")
print("===== CHECK COMPLETE =====")
