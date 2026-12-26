# services/rag_qa.py
import requests
from core.config import DEEPSEEK_API_KEY
from core.db import get_db_connection
from core.embedding import get_embedding


def retrieve_chunks(question: str, top_k: int = 4, fetch_multiplier: int = 5) -> list:
    """
    混合检索：向量路 + 全文路，RRF 融合。
    - 每路各取 top_k * fetch_multiplier 条（默认 4*5 = 20）
    - FULL OUTER JOIN 后按 RRF 分数降序
    - 取 top_k 条 chunk_content 返回

    注意：参数顺序必须与 SQL 中 %s 出现顺序严格一致。
    """
    query_vector = get_embedding(question)
    fetch_k = top_k * fetch_multiplier  # 20

    conn, cursor = get_db_connection()
    try:
        sql = """
        WITH vector_ranked AS (
            SELECT id,
                   ROW_NUMBER() OVER (ORDER BY embedding <=> %s::vector) AS v_rank
            FROM metadata_docs
            ORDER BY embedding <=> %s::vector
            LIMIT %s
        ),
        keyword_ranked AS (
            SELECT id,
                   ROW_NUMBER() OVER (
                       ORDER BY ts_rank_cd(
                           search_tsv,
                           websearch_to_tsquery('english', %s)
                       ) DESC
                   ) AS k_rank
            FROM metadata_docs
            WHERE search_tsv @@ websearch_to_tsquery('english', %s)
            ORDER BY ts_rank_cd(
                search_tsv,
                websearch_to_tsquery('english', %s)
            ) DESC
            LIMIT %s
        ),
        fused AS (
            SELECT COALESCE(v.id, k.id) AS id,
                   COALESCE(1.0 / (60 + v.v_rank), 0)
                 + COALESCE(1.0 / (60 + k.k_rank), 0) AS rrf_score
            FROM vector_ranked v
            FULL OUTER JOIN keyword_ranked k ON v.id = k.id
        )
        SELECT m.chunk_content, f.rrf_score
        FROM fused f
        JOIN metadata_docs m ON m.id = f.id
        ORDER BY f.rrf_score DESC
        LIMIT %s;
        """
        # 参数顺序：vector_ranked 的 2 个 vector + 1 个 fetch_k
        #         + keyword_ranked 的 3 个 question + 1 个 fetch_k
        #         + 外层 LIMIT 的 top_k
        cursor.execute(
            sql,
            (
                query_vector, query_vector, fetch_k,
                question, question, question, fetch_k,
                top_k,
            ),
        )
        rows = cursor.fetchall()
        return [r["chunk_content"] for r in rows]
    finally:
        cursor.close()
        conn.close()


def generate_answer(question: str, context_chunks: list) -> str:
    """把检索到的文档片段拼进 Prompt，让 DeepSeek 回答"""
    url = "https://api.deepseek.com/chat/completions"
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }

    context = "\n\n---\n\n".join(context_chunks)

    prompt = f"""
You are a senior data analyst answering business questions about the HR database.
You MUST answer ONLY based on the provided metadata documentation.
When the answer requires actual data rows that are not in the documentation:
  > - STILL provide the SQL that would compute the answer
  > - THEN state "INSUFFICIENT CONTEXT: actual values require executing SQL against the live database"
  > - Do NOT refuse to give SQL
=== METADATA DOCUMENTATION ===
{context}
=== END DOCUMENTATION ===

Question: {question}
"""

    data = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
    }

    response = requests.post(url, headers=headers, json=data)
    if response.status_code == 200:
        return response.json()["choices"][0]["message"]["content"].strip()
    else:
        raise Exception(f"LLM API报错: {response.text}")


def run_rag_qa(question: str) -> dict:
    chunks = retrieve_chunks(question, top_k=4)
    answer = generate_answer(question, chunks)
    return {
        "question": question,
        "retrieved_chunks": len(chunks),
        "retrieved_previews": [c.replace("\n", " ")[:80] for c in chunks],
        "answer": answer,
    }