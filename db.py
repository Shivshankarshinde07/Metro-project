import sqlite3
import uuid
from pathlib import Path


DB_PATH = Path(__file__).with_name("industrial_commerce.db")


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    with get_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS parts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                supplier TEXT NOT NULL,
                location TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                price REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                part_id INTEGER NOT NULL,
                requester_name TEXT NOT NULL,
                requester_location TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                tracking_code TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (part_id) REFERENCES parts(id)
            );
            """
        )


init_db()


def get_parts():
    with get_connection() as connection:
        rows = connection.execute("SELECT * FROM parts ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]


def add_part(part_data):
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO parts (name, category, supplier, location, quantity, price)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                part_data["name"],
                part_data["category"],
                part_data["supplier"],
                part_data["location"],
                part_data["quantity"],
                part_data["price"],
            ),
        )
        return [dict(connection.execute("SELECT * FROM parts WHERE id = ?", (cursor.lastrowid,)).fetchone())]


def add_request(request_data):
    tracking_code = uuid.uuid4().hex[:10].upper()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO requests (
                part_id, requester_name, requester_location, quantity, status, tracking_code
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                request_data["part_id"],
                request_data["requester_name"],
                request_data["requester_location"],
                request_data["quantity"],
                request_data.get("status", "Pending"),
                tracking_code,
            ),
        )
        row = connection.execute("SELECT * FROM requests WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return [dict(row)]


def get_requests():
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT requests.*, parts.name AS part_name, parts.supplier AS supplier,
                   parts.location AS part_location, parts.price AS price
            FROM requests
            JOIN parts ON parts.id = requests.part_id
            ORDER BY requests.created_at DESC
            """
        ).fetchall()
        requests = []
        for row in rows:
            item = dict(row)
            item["parts"] = {
                "name": item.pop("part_name"),
                "supplier": item.pop("supplier"),
                "location": item.pop("part_location"),
                "price": item.pop("price"),
            }
            requests.append(item)
        return requests


def get_request_by_tracking_code(tracking_code):
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT requests.*, parts.name AS part_name, parts.supplier AS supplier,
                   parts.location AS part_location, parts.price AS price
            FROM requests
            JOIN parts ON parts.id = requests.part_id
            WHERE requests.tracking_code = ?
            """,
            (tracking_code.upper(),),
        ).fetchone()
        if row is None:
            return None
        item = dict(row)
        item["parts"] = {
            "name": item.pop("part_name"),
            "supplier": item.pop("supplier"),
            "location": item.pop("part_location"),
            "price": item.pop("price"),
        }
        return item


def process_request(request_id, decision):
    with get_connection() as connection:
        request = connection.execute(
            "SELECT part_id, quantity, status FROM requests WHERE id = ?", (request_id,)
        ).fetchone()
        if request is None:
            raise ValueError("Request not found.")
        if request["status"] != "Pending":
            raise ValueError("Request has already been processed.")

        if decision == "Approved":
            part = connection.execute(
                "SELECT quantity FROM parts WHERE id = ?", (request["part_id"],)
            ).fetchone()
            if part is None or part["quantity"] < request["quantity"]:
                raise ValueError("Not enough stock.")
            connection.execute(
                "UPDATE parts SET quantity = quantity - ? WHERE id = ?",
                (request["quantity"], request["part_id"]),
            )

        connection.execute(
            "UPDATE requests SET status = ? WHERE id = ?", (decision, request_id)
        )
        return dict(connection.execute("SELECT * FROM requests WHERE id = ?", (request_id,)).fetchone())
