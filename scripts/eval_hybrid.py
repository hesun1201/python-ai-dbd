# scripts/eval_hybrid.py
"""
专门测试"混合检索 vs 纯向量检索"的检索层差异。
只看"检索命中的 chunk"，不调 LLM —— 因为目的是验证 retrieval layer，不是 generation layer。
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.db import get_db_connection
from core.embedding import get_embedding

# 这 6 题是"精确 token / 枚举值 / 代码标识符"类问题——向量路可能漏，全文路应命中
HYBRID_TEST_QUESTIONS = [
    "What does Rule 1 say?",
    "Which department is deptno 40?",
    "What does COALESCE do in this schema?",
    "List all chunks mentioning empno.",
    "What is the constraint on ename?",
    "What is the WARNING at the top of Section 4?",
]


def compare_retrieval(question: str, top_k: int = 4, fetch_k: int = 20):
    """对比纯向量 top_k 和混合检索 top_k 的 chunk id 差异"""
    qv = get_embedding(question)
    conn, cursor = get_db_connection()
    try:
        # 纯向量
        cursor.execute("""
            SELECT id FROM metadata_docs
            ORDER BY embedding <=> %s::vector
            LIMIT %s
        """, (qv, top_k))
        vec_top = [r["id"] for r in cursor.fetchall()]

        # 混合 (RRF)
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
                   COALESCE(1.0/(60+v.v_rank),0) + COALESCE(1.0/(60+k.k_rank),0) AS rrf
            FROM vector_ranked v FULL OUTER JOIN keyword_ranked k ON v.id=k.id
        )
        SELECT f.id FROM fused f ORDER BY f.rrf DESC LIMIT %s;
        """, (qv, qv, fetch_k, question, question, question, fetch_k, top_k))
        hybrid_top = [r["id"] for r in cursor.fetchall()]

        # keyword 路命中数
        cursor.execute("""
            SELECT count(*) AS c FROM metadata_docs
            WHERE search_tsv @@ websearch_to_tsquery('english', %s)
        """, (question,))
        kw_count = cursor.fetchone()["c"]

        return vec_top, hybrid_top, kw_count
    finally:
        cursor.close()
        conn.close()


def main():
    print(f"Comparing pure-vector vs hybrid retrieval on {len(HYBRID_TEST_QUESTIONS)} questions\n")
    summary = {"same": 0, "different": 0, "no_kw": 0}
    for i, q in enumerate(HYBRID_TEST_QUESTIONS, 1):
        vec_top, hybrid_top, kw_count = compare_retrieval(q)
        changed = vec_top != hybrid_top
        print("=" * 80)
        print(f"[{i}] Q: {q}")
        print(f"  keyword hits (total): {kw_count}")
        print(f"  pure vector top 4:    {vec_top}")
        print(f"  hybrid RRF top 4:     {hybrid_top}")
        print(f"  top 4 changed?        {'YES ✅' if changed else 'no'}")
        if changed:
            summary["different"] += 1
            added = set(hybrid_top) - set(vec_top)
            removed = set(vec_top) - set(hybrid_top)
            print(f"  + added:   {added}")
            print(f"  - removed: {removed}")
        else:
            summary["same"] += 1
        if kw_count == 0:
            summary["no_kw"] += 1
    print("\n" + "=" * 80)
    print(f"Summary: {summary['different']}/{len(HYBRID_TEST_QUESTIONS)} questions show different top-4 (hybrid changed something)")
    print(f"         {summary['same']} unchanged, {summary['no_kw']} had 0 keyword hits")


if __name__ == "__main__":
    main()