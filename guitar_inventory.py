#!/usr/bin/env python3


import sqlite3
from sqlite3 import Connection
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
import os
import argparse

DB_FILENAME = "guitar_store.db"



# Database Setup

# The basic building blocks for storing and organizing the data.
def get_connection(db_filename: str = DB_FILENAME) -> Connection:
    # Open (or create if doesn't exist) the database file and allow rows to be accessed by column name.
    conn = sqlite3.connect(db_filename)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables(conn: Connection):
    # Create the tables if they don't already exist.
    cur = conn.cursor()

    # suppliers (who supplies the guitars)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS suppliers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        contact TEXT,
        phone TEXT
    );
    """)

    # guitars (each inventory item (make, model, price, stock, and supplier link))
    cur.execute("""
    CREATE TABLE IF NOT EXISTS guitars (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        make TEXT NOT NULL,
        model TEXT NOT NULL,
        year INTEGER,
        price REAL NOT NULL,
        quantity INTEGER NOT NULL DEFAULT 0,
        supplier_id INTEGER,
        FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
    );
    """)

    # sales (simple record of sales (which guitar, how many, when, and total price))
    cur.execute("""
    CREATE TABLE IF NOT EXISTS sales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        guitar_id INTEGER NOT NULL,
        quantity_sold INTEGER NOT NULL,
        sale_date TEXT NOT NULL,
        total_price REAL NOT NULL,
        FOREIGN KEY (guitar_id) REFERENCES guitars(id)
    );
    """)
    conn.commit()


def reset_db(db_filename: str = DB_FILENAME):
    # Deletes existing database file for clean start when running the program
    if os.path.exists(db_filename):
        os.remove(db_filename)
        print(f"Removed existing database: {db_filename}")
    else:
        print("No existing database to remove.")



# This section adds example suppliers, guitars, and a couple of sales records when the tables 
# are empty.
def seed_data_if_empty(conn: Connection):
    cur = conn.cursor()
    # Seed suppliers if none exist yet
    cur.execute("SELECT COUNT(*) AS cnt FROM suppliers;")
    if cur.fetchone()["cnt"] == 0:
        suppliers = [
            ("StringWorld", "Alice Johnson", "555-0101"),
            ("FretMasters", "Carlos Diaz", "555-0202"),
            ("ToneWorks", "Mei Lin", "555-0303"),
        ]
        cur.executemany("INSERT INTO suppliers (name, contact, phone) VALUES (?, ?, ?);", suppliers)
        conn.commit()

    # Seed guitars if none exist yet
    cur.execute("SELECT COUNT(*) AS cnt FROM guitars;")
    if cur.fetchone()["cnt"] == 0:
        # These entries reference supplier ids seeded above (1, 2, 3)
        guitars = [
            ("Fender", "Stratocaster", 2019, 1499.99, 5, 1),
            ("Gibson", "Les Paul Standard", 2018, 2499.00, 2, 2),
            ("Ibanez", "RG550", 2020, 999.50, 7, 3),
            ("PRS", "Custom 24", 2021, 3299.00, 1, 2),
        ]
        cur.executemany("""
            INSERT INTO guitars (make, model, year, price, quantity, supplier_id)
            VALUES (?, ?, ?, ?, ?, ?);
        """, guitars)
        conn.commit()

    # Seed a couple of sales so aggregates have data to show
    cur.execute("SELECT COUNT(*) AS cnt FROM sales;")
    if cur.fetchone()["cnt"] == 0:
        sales = [
            (1, 1, "2025-04-01", 1499.99),
            (3, 2, "2025-04-05", 1999.00),
        ]
        cur.executemany("INSERT INTO sales (guitar_id, quantity_sold, sale_date, total_price) VALUES (?, ?, ?, ?);", sales)
        # Update inventory to reflect the seeded sales
        cur.execute("UPDATE guitars SET quantity = quantity - 1 WHERE id = 1;")
        cur.execute("UPDATE guitars SET quantity = quantity - 2 WHERE id = 3;")
        conn.commit()


# CRUD functions that add, retrieve, change, and remove data.
def add_supplier(conn: Connection, name: str, contact: Optional[str], phone: Optional[str]) -> int:
    # Add a supplier if it doesn't already exist, otherwise return the existing id.
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO suppliers (name, contact, phone) VALUES (?, ?, ?);", (name, contact, phone))
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        # If the supplier name already exists (UNIQUE), return its id instead.
        cur.execute("SELECT id FROM suppliers WHERE name = ?;", (name,))
        row = cur.fetchone()
        if row:
            return row["id"]
        else:
            raise


def add_guitar(conn: Connection, make: str, model: str, year: Optional[int], price: float, quantity: int, supplier_id: Optional[int] = None) -> int:
    # Add a new guitar model to the inventory.
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO guitars (make, model, year, price, quantity, supplier_id)
        VALUES (?, ?, ?, ?, ?, ?);
    """, (make, model, year, price, quantity, supplier_id))
    conn.commit()
    return cur.lastrowid


def get_all_guitars(conn: Connection) -> List[sqlite3.Row]:
    # Return all guitars in the database (simple listing).
    cur = conn.cursor()
    cur.execute("SELECT * FROM guitars ORDER BY make, model;")
    return cur.fetchall()


def get_guitar_by_id(conn: Connection, guitar_id: int) -> Optional[sqlite3.Row]:
    # Return a single guitar row by its id.
    cur = conn.cursor()
    cur.execute("SELECT * FROM guitars WHERE id = ?;", (guitar_id,))
    return cur.fetchone()


def update_guitar(conn: Connection, guitar_id: int, updates: Dict[str, Any]) -> bool:
    # Change one or more fields for a guitar.
    # The updates dict maps column names to new values.
    if not updates:
        return False
    allowed = {"make", "model", "year", "price", "quantity", "supplier_id"}
    set_parts = []
    params = []
    for k, v in updates.items():
        if k not in allowed:
            raise ValueError(f"Invalid column: {k}")
        set_parts.append(f"{k} = ?")
        params.append(v)
    params.append(guitar_id)
    sql = f"UPDATE guitars SET {', '.join(set_parts)} WHERE id = ?;"
    cur = conn.cursor()
    cur.execute(sql, params)
    conn.commit()
    return cur.rowcount > 0


def delete_guitar(conn: Connection, guitar_id: int) -> bool:
    # Remove a guitar from the inventory by id.
    cur = conn.cursor()
    cur.execute("DELETE FROM guitars WHERE id = ?;", (guitar_id,))
    conn.commit()
    return cur.rowcount > 0


# Stretch: Join and Aggregates
def guitars_with_suppliers(conn: Connection) -> List[sqlite3.Row]:
    # Show each guitar along with its supplier info.
    cur = conn.cursor()
    cur.execute("""
    SELECT g.id, g.make, g.model, g.year, g.price, g.quantity,
           s.id AS supplier_id, s.name AS supplier_name, s.contact, s.phone
    FROM guitars g
    LEFT JOIN suppliers s ON g.supplier_id = s.id
    ORDER BY g.make, g.model;
    """)
    return cur.fetchall()


def total_inventory_value(conn: Connection) -> float:
    # Calculate total value of all guitars in stock (price * quantity).
    cur = conn.cursor()
    cur.execute("SELECT SUM(price * quantity) as total_value FROM guitars;")
    row = cur.fetchone()
    return float(row["total_value"] or 0.0)


def average_guitar_price(conn: Connection) -> float:
    # Average price across all guitar models.
    cur = conn.cursor()
    cur.execute("SELECT AVG(price) as avg_price FROM guitars;")
    row = cur.fetchone()
    return float(row["avg_price"] or 0.0)


def inventory_count_by_supplier(conn: Connection) -> List[sqlite3.Row]:
    # For each supplier, show how many models they supply, how many items are in stock,
    # and the total value of those items. This uses GROUP BY with aggregates.
    cur = conn.cursor()
    cur.execute("""
    SELECT s.id AS supplier_id, s.name AS supplier_name,
           COUNT(g.id) AS num_models,
           SUM(g.quantity) AS total_quantity,
           SUM(g.quantity * g.price) AS total_value
    FROM suppliers s
    LEFT JOIN guitars g ON g.supplier_id = s.id
    GROUP BY s.id, s.name
    ORDER BY total_value DESC;
    """)
    return cur.fetchall()


def top_priced_guitar(conn: Connection) -> Optional[sqlite3.Row]:
    # Find the most expensive guitar.
    cur = conn.cursor()
    cur.execute("""
    SELECT id, make, model, price
    FROM guitars
    ORDER BY price DESC
    LIMIT 1;
    """)
    return cur.fetchone()



# recording and summarizing sales

# The add_sale function checks stock first, inserts a sale record, and then reduces inventory
def add_sale(conn: Connection, guitar_id: int, quantity_sold: int, sale_date: Optional[str] = None):
    # Use a timezone-aware current date if none is provided.
    if sale_date is None:
        sale_date = datetime.now(timezone.utc).date().isoformat()

    cur = conn.cursor()
    cur.execute("SELECT price, quantity FROM guitars WHERE id = ?;", (guitar_id,))
    row = cur.fetchone()
    if not row:
        raise ValueError("Guitar not found")

    price = row["price"]
    current_qty = row["quantity"]
    new_quantity = current_qty - quantity_sold

    # If not enough stock, show an error and do not modify the database.
    if new_quantity < 0:
        raise ValueError("Not enough stock to complete the sale")

    total_price = price * quantity_sold

    # Insert sale and update inventory together, then commit the changes.
    cur.execute("INSERT INTO sales (guitar_id, quantity_sold, sale_date, total_price) VALUES (?, ?, ?, ?);",
                (guitar_id, quantity_sold, sale_date, total_price))
    cur.execute("UPDATE guitars SET quantity = ? WHERE id = ?;", (new_quantity, guitar_id))
    conn.commit()
    return cur.lastrowid


def sales_summary(conn: Connection) -> Dict[str, Any]:
    # Provide a small summary: total revenue, average sale amount, and number of sales.
    cur = conn.cursor()
    cur.execute("SELECT SUM(total_price) as total_revenue, AVG(total_price) as avg_sale, COUNT(*) as num_sales FROM sales;")
    row = cur.fetchone()
    return {
        "total_revenue": float(row["total_revenue"] or 0.0),
        "avg_sale": float(row["avg_sale"] or 0.0),
        "num_sales": int(row["num_sales"] or 0)
    }


# -------------------------
# PRINT HELPERS
# -------------------------
# Small utility to make tabular output readable when you run the demo. (Used AI to help with this)
def print_rows(rows: List[sqlite3.Row]):
    if not rows:
        print("(no rows)")
        return
    cols = rows[0].keys()
    col_widths = {col: max(len(col), max((len(str(r[col])) if r[col] is not None else 4) for r in rows)) for col in cols}
    header = " | ".join(col.ljust(col_widths[col]) for col in cols)
    sep = "-+-".join("-" * col_widths[col] for col in cols)
    print(header)
    print(sep)
    for r in rows:
        print(" | ".join((str(r[col]) if r[col] is not None else "NULL").ljust(col_widths[col]) for col in cols))




# DEMO: This function lists the inventory, adds items, updates items, shows joined data
# calculates summaries, records a sale, and deletes an item.
def demo(reset=False):
    if reset:
        reset_db()
    conn = get_connection()
    create_tables(conn)
    seed_data_if_empty(conn)

    print("\n=== INITIAL GUITARS ===")
    guitars = get_all_guitars(conn)
    print_rows(guitars)

    # Add a new supplier and guitar (shows how to create new data)
    new_supplier_id = add_supplier(conn, "NewTone Supplies", "Liam O'Connor", "555-4040")
    new_guitar_id = add_guitar(conn, "Yamaha", "Revstar RS502", 2022, 899.99, 4, supplier_id=new_supplier_id)
    print(f"\nAdded new supplier id={new_supplier_id} and guitar id={new_guitar_id}\n")

    print("=== GUITARS AFTER ADD ===")
    print_rows(get_all_guitars(conn))

    # Update the new guitar (shows how to change stored information)
    updated = update_guitar(conn, new_guitar_id, {"price": 849.99, "quantity": 6})
    print(f"\nUpdate guitar id={new_guitar_id} -> success={updated}")
    print_rows([get_guitar_by_id(conn, new_guitar_id)])

    # JOIN example: show guitars with their supplier info
    print("\n=== GUITARS WITH SUPPLIERS (JOIN) ===")
    jrows = guitars_with_suppliers(conn)
    print_rows(jrows)

    # Aggregate examples: total inventory value and average price
    total_value = total_inventory_value(conn)
    avg_price = average_guitar_price(conn)
    top_g = top_priced_guitar(conn)
    print("\n=== AGGREGATE SUMMARIES ===")
    print(f"Total inventory value (SUM price * quantity): ${total_value:,.2f}")
    print(f"Average guitar price (AVG price): ${avg_price:,.2f}")
    if top_g:
        print(f"Most expensive guitar: {top_g['make']} {top_g['model']} at ${top_g['price']:,.2f}")

    # Grouped summary by supplier
    print("\n=== INVENTORY COUNT BY SUPPLIER (GROUP BY) ===")
    supplier_stats = inventory_count_by_supplier(conn)
    print_rows(supplier_stats)

    # Attempt to add a sale: demonstrates validation and updating inventory
    try:
        print("\nAdding a sale: selling 2 of guitar id=1")
        sale_id = add_sale(conn, guitar_id=1, quantity_sold=2)
        print(f"Sale recorded with id {sale_id}")
    except ValueError as e:
        print("Sale error:", e)

    # Sales summary: shows revenue totals (SUM), average sale (AVG), and count (COUNT)
    print("\n=== SALES SUMMARY ===")
    ssum = sales_summary(conn)
    print(f"Total revenue: ${ssum['total_revenue']:,.2f}, Average sale: ${ssum['avg_sale']:,.2f}, Number of sales: {ssum['num_sales']}")

    # Delete the guitar we added earlier to show how deletion works
    deleted = delete_guitar(conn, new_guitar_id)
    print(f"\nDeleted guitar id={new_guitar_id} -> success={deleted}")

    print("\n=== FINAL GUITARS ===")
    print_rows(get_all_guitars(conn))

    conn.close()


# Simple command line interface
# Use --reset when running the file if you want to delete the existing database and start fresh for 
# your demo.
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Guitar store inventory demo")
    parser.add_argument("--reset", action="store_true", help="Delete the database file and start fresh")
    args = parser.parse_args()
    demo(reset=args.reset)
