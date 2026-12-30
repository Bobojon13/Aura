import sqlite3
import os
from pathlib import Path
from brain import ask

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "memory" / "aura.db"

SYSTEM_PROMPT = """
Ты AURA — персональный интеллектуальный агент пользователя.
Отвечай на русском языке, если пользователь не просит другой язык.
Будь точным, не выдумывай факты и обозначай неопределённость.
Не выполняй опасные действия без явного подтверждения пользователя.
"""

def initialize():
    os.umask(0o077)
    DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

def save(role, content):
    with sqlite3.connect(DB) as conn:
        conn.execute(
            "INSERT INTO messages (role, content) VALUES (?, ?)",
            (role, content)
        )

def get_history(limit=20):
    with sqlite3.connect(DB) as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?",
            (limit,)
        ).fetchall()
    return [{"role": r, "content": c} for r, c in reversed(rows)]

def status():
    print("\nAURA STATUS")
    print("Database: OK")
    print("Memory:", DB)
    with sqlite3.connect(DB) as conn:
        count = conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    print("Saved messages:", count)
    print("Cloud AI: проверяется при отправке сообщения\n")

def show_history():
    for item in get_history(12):
        label = "Ты" if item["role"] == "user" else "AURA"
        print(f"\n{label}: {item['content'][:500]}")

def main():
    initialize()

    print("=" * 35)
    print("       AURA PERSONAL AGENT")
    print("=" * 35)
    print("Команды: /help, /status, /history, /public <текст>, /exit")

    while True:
        try:
            user_input = input("\nТы: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nAURA завершает работу.")
            break

        if not user_input:
            continue

        if user_input == "/exit":
            print("AURA завершает работу.")
            break

        if user_input == "/help":
            print("Обычный текст сохраняется локально; /public отправляет только явно несекретный запрос разрешённой модели.")
            print("/status — состояние системы")
            print("/history — последние сообщения")
            print("/exit — выход")
            continue

        if user_input == "/status":
            status()
            continue

        if user_input == "/history":
            show_history()
            continue

        save("user", user_input)

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        # Only the newest explicitly public prompt can leave this local process.
        # The local SQLite history is never sent automatically.
        if not user_input.startswith("/public "):
            print("AURA: Сохранено локально. Для сетевого запроса с несекретным текстом используй /public <текст>.")
            continue
        public_text = user_input.removeprefix("/public ").strip()
        if not public_text:
            continue
        messages.append({"role": "user", "content": public_text})

        print("\nAURA: Думаю...")

        answer, error = ask(messages)

        if error:
            print("AURA:", error)
            continue

        save("assistant", answer)
        print("\nAURA:", answer)

if __name__ == "__main__":
    main()
