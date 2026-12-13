# core/db.py
import psycopg2
from psycopg2.extras import RealDictCursor
from core.config import DB_CONN_STRING

def get_db_connection():
    """返回连接对象和游标，类似返回 Oracle 的 Ref Cursor"""
    conn = psycopg2.connect(DB_CONN_STRING)
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    return conn, cursor