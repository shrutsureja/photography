import os
import psycopg
from pgvector.psycopg import register_vector

DSN = os.getenv("DATABASE_URL", "postgresql://face:face@localhost:5432/facesearch")


def get_conn():
    conn = psycopg.connect(DSN, autocommit=True)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS photos (
                id SERIAL PRIMARY KEY,
                path TEXT UNIQUE NOT NULL
            )""")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS faces (
                id SERIAL PRIMARY KEY,
                photo_id INT NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
                embedding vector(512) NOT NULL
            )""")
        # HNSW index with cosine distance (good for large collections)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS faces_embedding_idx
            ON faces USING hnsw (embedding vector_cosine_ops)""")
