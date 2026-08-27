"""
Order database using SQLite (built into Python, no server to install).

Run this once to create data/orders.db with sample orders. Replace the
sample data with your real orders table, or point get_connection() at
your actual production database later.
"""
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "orders.db")
# Falls back to a sibling data/ folder if that's how your files are laid out
if not os.path.exists(os.path.dirname(DB_PATH)):
    DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "orders.db")


def get_connection():
    return sqlite3.connect(DB_PATH)


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    # If an older version of this file created the table with fewer
    # columns (e.g. before price/description existed), drop and recreate
    # it instead of erroring — this is sample/demo data, not real orders,
    # so it's safe to rebuild. Real production use should use a proper
    # migration tool instead of this.
    cur.execute("PRAGMA table_info(orders)")
    existing_columns = cur.fetchall()
    if existing_columns and len(existing_columns) != 7:
        cur.execute("DROP TABLE orders")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            customer_phone TEXT,
            item TEXT,
            price TEXT,
            description TEXT,
            status TEXT,
            expected_delivery TEXT
        )
    """)

    # Sample data — replace with your real orders, or write a script that
    # syncs this table from your actual e-commerce/order system.
    sample_orders = [
        ("1001", "9876543210", "Wireless earbuds", "₹1,499",
         "In-ear wireless earbuds, 20hr battery, touch controls",
         "Shipped", "2026-08-29"),
        ("1002", "9876501234", "Phone case", "₹299",
         "Silicone phone case, shockproof, matte black",
         "Delivered", "2026-08-24"),
        ("1003", "9123456789", "Bluetooth speaker", "₹2,199",
         "Portable speaker, 10hr battery, IPX5 water resistant",
         "Processing", "2026-09-02"),
        ("1004", "9988776655", "Laptop stand", "₹899",
         "Aluminum adjustable laptop stand, foldable",
         "Cancelled", None),
    ]
    cur.executemany(
        "INSERT OR IGNORE INTO orders VALUES (?, ?, ?, ?, ?, ?, ?)", sample_orders
    )
    conn.commit()
    conn.close()
    print(f"Order database ready at {DB_PATH}")


def get_order(order_id: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    return {
        "order_id": row[0],
        "customer_phone": row[1],
        "item": row[2],
        "price": row[3],
        "description": row[4],
        "status": row[5],
        "expected_delivery": row[6],
    }


def get_orders_by_phone(phone: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM orders WHERE customer_phone = ?", (phone,))
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "order_id": r[0],
            "customer_phone": r[1],
            "item": r[2],
            "price": r[3],
            "description": r[4],
            "status": r[5],
            "expected_delivery": r[6],
        }
        for r in rows
    ]


def cancel_order(order_id: str):
    """Attempts to cancel an order. Returns (success, message).

    Mirrors the rule already stated in the KB article: orders that have
    already shipped or been delivered can't be cancelled from here.
    """
    order = get_order(order_id)
    if not order:
        return False, f"I couldn't find any order with the number {order_id}."

    if order["status"] in ("Shipped", "Delivered"):
        return False, (
            f"Order {order_id} has already been {order['status'].lower()}, "
            "so it can't be cancelled here — it can still be returned after "
            "delivery, or a human agent can help with special cases."
        )

    if order["status"] == "Cancelled":
        return False, f"Order {order_id} is already cancelled."

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE orders SET status = 'Cancelled' WHERE order_id = ?", (order_id,))
    conn.commit()
    conn.close()
    return True, f"Order {order_id} has been cancelled. A refund will be processed within 5-7 business days."


if __name__ == "__main__":
    init_db()
    print(get_order("1001"))
    print(get_orders_by_phone("9876543210"))