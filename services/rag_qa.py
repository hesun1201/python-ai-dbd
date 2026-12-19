# services/rag_qa.py
import requests
from core.config import DEEPSEEK_API_KEY
from core.db import get_db_connection
from core.embedding import get_embedding


def retrieve_chunks(question: str, top_k: int = 3) -> list:
    """向量检索 metadata_docs，返回最匹配的 top_k 个 chunk"""
    query_vector = get_embedding(question)
    conn, cursor = get_db_connection()
    try:
        sql = """
            SELECT chunk_content
            FROM metadata_docs
            ORDER BY embedding <=> %s::vector
            LIMIT %s;
        """
        cursor.execute(sql, (query_vector, top_k))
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