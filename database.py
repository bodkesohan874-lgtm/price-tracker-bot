import sqlite3

DB_NAME = "tracker.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            url TEXT NOT NULL,
            target_price REAL NOT NULL,
            last_price REAL
        )
    ''')
    conn.commit()
    conn.close()

def add_product(chat_id, url, target_price, last_price):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        "INSERT INTO products (chat_id, url, target_price, last_price) VALUES (?, ?, ?, ?)",
        (chat_id, url, target_price, last_price)
    )
    conn.commit()
    conn.close()

def get_all_products():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT id, chat_id, url, target_price FROM products")
    rows = c.fetchall()
    conn.close()
    return rows

def get_user_products(chat_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT id, url, target_price, last_price FROM products WHERE chat_id = ?", (chat_id,))
    rows = c.fetchall()
    conn.close()
    return rows

def remove_product(product_id, chat_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM products WHERE id = ? AND chat_id = ?", (product_id, chat_id))
    deleted = c.rowcount
    conn.commit()
    conn.close()
    return deleted > 0
