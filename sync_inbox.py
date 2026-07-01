"""sync_inbox.py — Real-time polling sync from SQL Server to MySQL.

Polls a SQL Server table for new rows every POLL_INTERVAL seconds,
filters by allowed senders, and inserts new rows into a MySQL table.
State is persisted in sync_state.txt so the script recovers automatically
from downtime or network interruptions without duplicating or skipping data.

Usage:
    cd D:\
    py sync_inbox.py

Requirements:
    pip install pyodbc pymysql
"""

import time
import logging
import sys

import pyodbc
import pymysql

import config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("sync.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("sms_sync")

STATE_FILE = "sync_state.txt"


def load_last_synced_id():
    """Load the last successfully synced record ID from the state file.
    Returns 0 if the file does not exist or cannot be parsed."""
    try:
        with open(STATE_FILE, "r") as f:
            return int(f.read().strip())
    except (FileNotFoundError, ValueError):
        return 0


def save_last_synced_id(record_id):
    """Persist the last successfully synced record ID to the state file."""
    with open(STATE_FILE, "w") as f:
        f.write(str(record_id))


def get_sqlserver_connection():
    """Open a SQL Server connection using Windows Authentication.
    A 10-second timeout prevents the script from hanging indefinitely."""
    conn_str = (
        f"DRIVER={{{config.SQLSERVER_DRIVER}}};"
        f"SERVER={config.SQLSERVER_HOST};"
        f"DATABASE={config.SQLSERVER_DATABASE};"
        f"Trusted_Connection=yes;"
    )
    return pyodbc.connect(conn_str, timeout=10)


def get_mysql_connection():
    """Open a MySQL connection with SSL (required for DigitalOcean Managed MySQL).
    All timeout values are set to 10 seconds to prevent silent hangs."""
    return pymysql.connect(
        host=config.MYSQL_HOST,
        port=config.MYSQL_PORT,
        user=config.MYSQL_USER,
        password=config.MYSQL_PASSWORD,
        database=config.MYSQL_DATABASE,
        ssl={"ssl": {}},
        charset="utf8mb4",
        connect_timeout=10,
        read_timeout=10,
        write_timeout=10,
    )


def fetch_new_rows(sqlserver_conn, last_id):
    """Fetch rows from SQL Server with record ID greater than last_id.

    JOINs against the terminal table to resolve internal terminal IDs
    to human-readable COM port names (e.g. COM8, COM17).
    Filters rows by allowed senders defined in config.ALLOWED_SENDERS.
    """
    placeholders = ",".join("?" * len(config.ALLOWED_SENDERS))
    cursor = sqlserver_conn.cursor()
    cursor.execute(
        f"""
        SELECT i.kode, i.tgl_entri, i.penerima, i.pengirim, i.tipe_pengirim,
               i.pesan, i.status, t.port_name AS kode_terminal, i.tgl_status,
               i.kode_reseller, i.kode_transaksi, i.is_jawaban,
               i.service_center, i.is_cs, i.kode_jawaban_cs, i.hash
        FROM dbo.inbox i
        LEFT JOIN dbo.terminal t ON i.kode_terminal = t.id
        WHERE i.kode > ?
          AND i.pengirim IN ({placeholders})
        ORDER BY i.kode ASC
        """,
        last_id,
        *config.ALLOWED_SENDERS,
    )
    rows = cursor.fetchall()
    cursor.close()
    return rows


def insert_rows_to_mysql(mysql_conn, rows):
    """Insert fetched rows into the MySQL target table.

    Uses INSERT IGNORE so the script is safe to re-run — duplicate rows
    (same primary key) are silently skipped rather than raising an error.
    kode_terminal is stored as VARCHAR to hold COM port names like 'COM8'.
    """
    cursor = mysql_conn.cursor()
    sql = """
        INSERT IGNORE INTO inbox
        (kode, tgl_entri, penerima, pengirim, tipe_pengirim, pesan,
         status, kode_terminal, tgl_status, kode_reseller,
         kode_transaksi, is_jawaban, service_center, is_cs,
         kode_jawaban_cs, hash)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    data = [tuple(row) for row in rows]
    cursor.executemany(sql, data)
    mysql_conn.commit()
    cursor.close()


def main():
    log.info("=== Sync started ===")
    last_id = load_last_synced_id()
    log.info(f"Resuming from record ID: {last_id}")

    while True:
        sqlserver_conn = None
        mysql_conn = None
        try:
            sqlserver_conn = get_sqlserver_connection()
            mysql_conn = get_mysql_connection()

            rows = fetch_new_rows(sqlserver_conn, last_id)

            if rows:
                insert_rows_to_mysql(mysql_conn, rows)
                last_id = rows[-1][0]
                save_last_synced_id(last_id)
                log.info(f"Synced {len(rows)} new row(s). Last record ID: {last_id}")
            else:
                log.debug("No new rows.")

        except Exception as e:
            log.error(f"Sync error: {e}")
        finally:
            # Always close connections to prevent stale handles from building up.
            if sqlserver_conn is not None:
                try:
                    sqlserver_conn.close()
                except Exception:
                    pass
            if mysql_conn is not None:
                try:
                    mysql_conn.close()
                except Exception:
                    pass

        time.sleep(config.POLL_INTERVAL)


if __name__ == "__main__":
    main()
