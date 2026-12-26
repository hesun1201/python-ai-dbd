# scripts/debug_hybrid.py
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.db import get_db_connection
from core.embedding import get_embedding

DEBUG_QUESTIONS = [
    "How do I join the emp table to the bonus table?",
    "What is the salary of the CEO of department 50?",
    "怎么计算员工的总收入？",
]

def debug_one(question: str, top_k: int = 4, fetch_k: int = 20):
    print("=" * 80)
    print(f"Q: {question}")
    print("-" * 80)

    qv = get_embedding(question)
    conn, cursor = get_db_connection()
    try:
        # 1. 向量路 top fetch_k
        cursor.execute("""
            SELECT id, ROW_NUMBER() OVER (ORDER BY embedding <=> %s::vector) AS r
            FROM metadata_docs
            ORDER BY embedding <=> %s::vector
            LIMIT %s
        """, (qv, qv, fetch_k))
        vec_rows = cursor.fetchall()
        print(f"[Vector path] top {len(vec_rows)}: {[(r['id'], r['r']) for r in vec_rows[:8]]}")

        # 2. 全文路 top fetch_k —— 关键看这个有没有结果
        cursor.execute("""
            SELECT id,
                   ROW_NUMBER() OVER (
                       ORDER BY ts_rank_cd(search_tsv, websearch_to_tsquery('english', %s)) DESC
                   ) AS r
            FROM metadata_docs
            WHERE search_tsv @@ websearch_to_tsquery('english', %s)
            ORDER BY ts_rank_cd(search_tsv, websearch_to_tsquery('english', %s)) DESC
            LIMIT %s
        """, (question, question, question, fetch_k))
        kw_rows = cursor.fetchall()
        print(f"[Keyword path] {len(kw_rows)} hits: {[(r['id'], r['r']) for r in kw_rows[:8]]}")

        # 3. tsquery 长什么样（诊断关键）
        cursor.execute("SELECT websearch_to_tsquery('english', %s) AS tsq", (question,))
        print(f"[tsquery] {cursor.fetchone()['tsq']!r}")

        # 4. 融合结果 top top_k
        cursor.execute("""
        WITH vector_ranked AS (
            SELECT id, ROW_NUMBER() OVER (ORDER BY embedding <=> %s::vector) AS v_rank
            FROM metadata_docs ORDER BY embedding <=> %s::vector LIMIT %s
        ),
        keyword_ranked AS (
            SELECT id, ROW_NUMBER() OVER (
                ORDER BY ts_rank_cd(search_tsv, websearch_to_tsquery('english', %s)) DESC
            ) AS k_rank
            FROM metadata_docs
            WHERE search_tsv @@ websearch_to_tsquery('english', %s)
            ORDER BY ts_rank_cd(search_tsv, websearch_to_tsquery('english', %s)) DESC
            LIMIT %s
        ),
        fused AS (
            SELECT COALESCE(v.id, k.id) AS id,
                   COALESCE(1.0 / (60 + v.v_rank), 0) + COALESCE(1.0 / (60 + k.k_rank), 0) AS rrf
            FROM vector_ranked v FULL OUTER JOIN keyword_ranked k ON v.id = k.id
        )
        SELECT f.id, f.rrf, left(m.chunk_content, 60) AS preview
        FROM fused f JOIN metadata_docs m ON m.id = f.id
        ORDER BY f.rrf DESC LIMIT %s;
        """, (qv, qv, fetch_k, question, question, question, fetch_k, top_k))
        fused_rows = cursor.fetchall()
        print(f"[Fused top {top_k}]")
        for r in fused_rows:
            print(f"  id={r['id']} rrf={r['rrf']:.4f} | {r['preview']}...")
    finally:
        cursor.close()
        conn.close()

for q in DEBUG_QUESTIONS:
    debug_one(q)