import sqlite3
import random

DB_NAME = "repair_shop_en.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _column_exists(cursor, table_name, column_name):
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = [row[1] for row in cursor.fetchall()]
    return column_name in columns


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            ticket_id INTEGER PRIMARY KEY AUTOINCREMENT,
            tracking_code TEXT UNIQUE NOT NULL,
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            device_type TEXT NOT NULL,
            issue_desc TEXT NOT NULL,
            technician_notes TEXT DEFAULT '',
            status TEXT DEFAULT 'Under Inspection',
            total_cost REAL DEFAULT 0.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    if not _column_exists(cursor, "tickets", "technician_notes"):
        cursor.execute("ALTER TABLE tickets ADD COLUMN technician_notes TEXT DEFAULT ''")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS spare_parts (
            part_id INTEGER PRIMARY KEY AUTOINCREMENT,
            part_name TEXT UNIQUE NOT NULL,
            stock_qty INTEGER NOT NULL,
            unit_price REAL NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ticket_parts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL,
            part_id INTEGER NOT NULL,
            quantity_used INTEGER DEFAULT 1,
            FOREIGN KEY (ticket_id) REFERENCES tickets (ticket_id),
            FOREIGN KEY (part_id) REFERENCES spare_parts (part_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS inventory_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            part_id INTEGER,
            part_name TEXT NOT NULL,
            action_type TEXT NOT NULL,
            qty_change INTEGER NOT NULL,
            ticket_code TEXT DEFAULT '',
            note TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS shop_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            shop_name TEXT NOT NULL,
            currency TEXT NOT NULL
        )
    """)

    cursor.execute("SELECT COUNT(*) FROM shop_settings")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO shop_settings (id, shop_name, currency) VALUES (1, ?, ?)",
            ("ProCare Service Center", "$"),
        )

    cursor.execute("SELECT COUNT(*) FROM spare_parts")
    if cursor.fetchone()[0] == 0:
        sample_parts = [
            ("Original Laptop Battery", 8, 1200.0),
            ("OLED Phone Screen", 5, 2500.0),
            ("Type-C Charging Port", 15, 250.0),
            ("512GB NVMe SSD", 6, 1800.0),
            ("Thermal Paste", 3, 150.0),
        ]
        cursor.executemany(
            "INSERT INTO spare_parts (part_name, stock_qty, unit_price) VALUES (?, ?, ?)",
            sample_parts,
        )

    cursor.execute("SELECT COUNT(*) FROM inventory_logs")
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT part_id, part_name, stock_qty FROM spare_parts")
        parts_rows = cursor.fetchall()
        for p in parts_rows:
            cursor.execute(
                """
                INSERT INTO inventory_logs (part_id, part_name, action_type, qty_change, ticket_code, note)
                VALUES (?, ?, 'INITIAL_STOCK', ?, '', 'Seeded initial inventory')
                """,
                (p["part_id"], p["part_name"], p["stock_qty"]),
            )

    cursor.execute("SELECT COUNT(*) FROM tickets")
    if cursor.fetchone()[0] == 0:
        sample_tickets = [
            ("REP-1001", "Ahmed Mahmoud", "01012345678", "HP Laptop", "Battery drains quickly", "Tested cell health; battery needs replacement.", "In Repair", 1350.0),
            ("REP-1002", "Sara Hassan", "01198765432", "Samsung Phone", "Cracked screen", "Replaced OLED panel and verified touch & display.", "Ready for Pickup", 2500.0),
            ("REP-1003", "Karim Adel", "01255443322", "Lenovo Laptop", "System running slow", "Diagnosed HDD bottleneck; upgrading to NVMe SSD.", "Under Inspection", 1800.0),
        ]
        cursor.executemany(
            """
            INSERT INTO tickets (tracking_code, customer_name, phone, device_type, issue_desc, technician_notes, status, total_cost)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            sample_tickets,
        )

    conn.commit()
    conn.close()


def generate_tracking_code():
    conn = get_connection()
    cursor = conn.cursor()
    while True:
        code = f"REP-{random.randint(1000, 9999)}"
        cursor.execute("SELECT 1 FROM tickets WHERE tracking_code = ?", (code,))
        if not cursor.fetchone():
            conn.close()
            return code