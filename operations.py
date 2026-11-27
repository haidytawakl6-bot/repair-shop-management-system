import urllib.parse
import pandas as pd
from database import get_connection, generate_tracking_code


def get_shop_settings():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT shop_name, currency FROM shop_settings WHERE id = 1")
    row = cursor.fetchone()
    conn.close()
    if row:
        return {"shop_name": row["shop_name"], "currency": row["currency"]}
    return {"shop_name": "ProCare Service Center", "currency": "$"}


def update_shop_settings(shop_name, currency):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE shop_settings SET shop_name = ?, currency = ? WHERE id = 1",
        (shop_name.strip(), currency.strip()),
    )
    conn.commit()
    conn.close()


def create_ticket(customer_name, phone, device_type, issue_desc, initial_cost=0.0, technician_notes=""):
    conn = get_connection()
    cursor = conn.cursor()
    tracking_code = generate_tracking_code()

    cursor.execute(
        """
        INSERT INTO tickets (tracking_code, customer_name, phone, device_type, issue_desc, technician_notes, status, total_cost)
        VALUES (?, ?, ?, ?, ?, ?, 'Under Inspection', ?)
        """,
        (
            tracking_code,
            customer_name.strip(),
            phone.strip(),
            device_type.strip(),
            issue_desc.strip(),
            technician_notes.strip(),
            float(initial_cost),
        ),
    )
    conn.commit()
    conn.close()
    return tracking_code


def get_all_tickets():
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT ticket_id, tracking_code, customer_name, phone, device_type,
               issue_desc, technician_notes, status, total_cost, created_at
        FROM tickets
        ORDER BY ticket_id DESC
        """,
        conn,
    )
    conn.close()
    return df


def search_tickets(query):
    clean_query = f"%{query.strip()}%"
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT ticket_id, tracking_code, customer_name, phone, device_type,
               issue_desc, technician_notes, status, total_cost, created_at
        FROM tickets
        WHERE tracking_code LIKE ? OR customer_name LIKE ? OR phone LIKE ? OR device_type LIKE ?
        ORDER BY ticket_id DESC
        """,
        conn,
        params=(clean_query, clean_query, clean_query, clean_query),
    )
    conn.close()
    return df


def get_customer_history(phone, name):
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT tracking_code, device_type, issue_desc, status, total_cost, created_at
        FROM tickets
        WHERE phone = ? OR LOWER(customer_name) = LOWER(?)
        ORDER BY ticket_id DESC
        """,
        conn,
        params=(phone.strip(), name.strip()),
    )
    conn.close()
    return df


def get_ticket_by_code(tracking_code):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM tickets WHERE UPPER(tracking_code) = UPPER(?)",
        (tracking_code.strip(),),
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_ticket_by_id(ticket_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tickets WHERE ticket_id = ?", (int(ticket_id),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def update_ticket_status_and_notes(ticket_id, new_status, technician_notes):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE tickets SET status = ?, technician_notes = ? WHERE ticket_id = ?",
        (new_status, technician_notes.strip(), int(ticket_id)),
    )
    conn.commit()
    conn.close()


def get_spare_parts():
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT part_id, part_name, stock_qty, unit_price FROM spare_parts ORDER BY part_name ASC",
        conn,
    )
    conn.close()
    return df


def get_inventory_logs():
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT log_id, part_name, action_type, qty_change, ticket_code, note, created_at
        FROM inventory_logs
        ORDER BY log_id DESC
        """,
        conn,
    )
    conn.close()
    return df


def add_spare_part(part_name, stock_qty, unit_price):
    clean_name = part_name.strip()
    qty = int(stock_qty)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO spare_parts (part_name, stock_qty, unit_price) VALUES (?, ?, ?)",
        (clean_name, qty, float(unit_price)),
    )
    part_id = cursor.lastrowid
    cursor.execute(
        """
        INSERT INTO inventory_logs (part_id, part_name, action_type, qty_change, ticket_code, note)
        VALUES (?, ?, 'NEW_PART', ?, '', 'Added new spare part to inventory')
        """,
        (part_id, clean_name, qty),
    )
    conn.commit()
    conn.close()


def restock_part(part_id, added_qty):
    qty = int(added_qty)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT part_name FROM spare_parts WHERE part_id = ?", (int(part_id),))
    row = cursor.fetchone()
    part_name = row["part_name"] if row else f"Part #{part_id}"

    cursor.execute(
        "UPDATE spare_parts SET stock_qty = stock_qty + ? WHERE part_id = ?",
        (qty, int(part_id)),
    )
    cursor.execute(
        """
        INSERT INTO inventory_logs (part_id, part_name, action_type, qty_change, ticket_code, note)
        VALUES (?, ?, 'RESTOCK', ?, '', 'Restocked spare part')
        """,
        (int(part_id), part_name, qty),
    )
    conn.commit()
    conn.close()


def assign_part_to_ticket(ticket_id, part_id, qty_used=1):
    qty_used = int(qty_used)
    if qty_used <= 0:
        return False, "Quantity must be greater than zero."

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT tracking_code FROM tickets WHERE ticket_id = ?", (int(ticket_id),))
    t_row = cursor.fetchone()
    tracking_code = t_row["tracking_code"] if t_row else f"#{ticket_id}"

    cursor.execute(
        "SELECT part_name, stock_qty, unit_price FROM spare_parts WHERE part_id = ?",
        (int(part_id),),
    )
    part = cursor.fetchone()
    if not part:
        conn.close()
        return False, "Spare part not found."

    if part["stock_qty"] < qty_used:
        conn.close()
        return False, f"Insufficient stock for '{part['part_name']}' ({part['stock_qty']} available)."

    added_cost = float(part["unit_price"]) * qty_used

    cursor.execute(
        "UPDATE spare_parts SET stock_qty = stock_qty - ? WHERE part_id = ?",
        (qty_used, int(part_id)),
    )
    cursor.execute(
        "INSERT INTO ticket_parts (ticket_id, part_id, quantity_used) VALUES (?, ?, ?)",
        (int(ticket_id), int(part_id), qty_used),
    )
    cursor.execute(
        "UPDATE tickets SET total_cost = total_cost + ? WHERE ticket_id = ?",
        (added_cost, int(ticket_id)),
    )
    cursor.execute(
        """
        INSERT INTO inventory_logs (part_id, part_name, action_type, qty_change, ticket_code, note)
        VALUES (?, ?, 'DEDUCTED', ?, ?, ?)
        """,
        (int(part_id), part["part_name"], -qty_used, tracking_code, f"Assigned to ticket {tracking_code}"),
    )

    conn.commit()
    conn.close()
    return True, f"Added '{part['part_name']}' ({qty_used}) and updated ticket cost."


def get_ticket_parts(ticket_id):
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT sp.part_name, tp.quantity_used, sp.unit_price,
               (tp.quantity_used * sp.unit_price) AS subtotal
        FROM ticket_parts tp
        JOIN spare_parts sp ON tp.part_id = sp.part_id
        WHERE tp.ticket_id = ?
        """,
        conn,
        params=(int(ticket_id),),
    )
    conn.close()
    return df


def build_invoice_text(ticket, parts_df, shop_name="ProCare Service Center", currency="$"):
    lines = [
        "=" * 50,
        f"        {shop_name.upper()} - RECEIPT",
        "=" * 50,
        f"Tracking Code : {ticket['tracking_code']}",
        f"Status        : {ticket['status']}",
        f"Date Logged   : {ticket['created_at']}",
        f"Customer Name : {ticket['customer_name']}",
        f"Phone         : {ticket['phone']}",
        f"Device        : {ticket['device_type']}",
        f"Issue         : {ticket['issue_desc']}",
    ]
    if ticket.get("technician_notes"):
        lines.append(f"Tech Notes    : {ticket['technician_notes']}")

    lines.extend([
        "-" * 50,
        "SPARE PARTS USED:",
    ])

    if parts_df.empty:
        lines.append("  No spare parts assigned.")
    else:
        for _, row in parts_df.iterrows():
            lines.append(
                f"  - {row['part_name']} | Qty: {int(row['quantity_used'])} "
                f"| Unit: {currency}{row['unit_price']:.2f} | Subtotal: {currency}{row['subtotal']:.2f}"
            )

    lines.extend([
        "-" * 50,
        f"TOTAL AMOUNT  : {currency}{float(ticket['total_cost']):.2f}",
        "=" * 50,
    ])
    return "\n".join(lines)


def build_customer_notification(ticket, shop_name, currency, lang="English", status_label=None):
    st_text = status_label or ticket["status"]
    if lang == "العربية":
        msg = (
            f"مرحباً {ticket['customer_name']}،\n"
            f"تحديث بخصوص جهازك ({ticket['device_type']}) في {shop_name}:\n"
            f"• كود التتبع: {ticket['tracking_code']}\n"
            f"• الحالة الحالية: {st_text}\n"
            f"• التكلفة الحالية: {float(ticket['total_cost']):.2f} {currency}"
        )
    else:
        msg = (
            f"Hello {ticket['customer_name']},\n"
            f"Update on your device ({ticket['device_type']}) at {shop_name}:\n"
            f"• Tracking Code: {ticket['tracking_code']}\n"
            f"• Current Status: {st_text}\n"
            f"• Current Total: {currency}{float(ticket['total_cost']):.2f}"
        )
    clean_phone = "".join(ch for ch in str(ticket["phone"]) if ch.isdigit())
    if clean_phone.startswith("0") and len(clean_phone) == 11:
        clean_phone = "2" + clean_phone
    wa_url = f"https://wa.me/{clean_phone}?text={urllib.parse.quote(msg)}" if clean_phone else ""
    return msg, wa_url