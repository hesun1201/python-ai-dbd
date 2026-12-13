# services/text2sql.py
import requests
from core.config import DEEPSEEK_API_KEY
from core.db import get_db_connection
from core.embedding import get_embedding

def generate_sql_with_llm(question: str, matched_fields: list) -> str:
    url = "https://api.deepseek.com/chat/completions"
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json"
    }
    
    fields_context = ""
    for f in matched_fields:
        fields_context += f"- 表名: {f['table_name']}, 字段名: {f['column_name']}, 含义: {f['content']}\n"
    
    prompt = f"""
    你是一个资深的 PostgreSQL 数据库专家。
    用户的问题是：“{question}”
    
    根据向量检索，为你提供了以下相关的数据库字段：
    {fields_context}
    
    请根据这些信息，生成一条可以在 PostgreSQL 中执行的 SQL 查询。
    要求：
    1. 只返回纯 SQL 语句，绝对不要包含任何 Markdown 格式（如 ```sql 和 ```）。
    2. 如果涉及表连接，请使用正确的 JOIN。
    3. 字段名和表名必须严格使用提供的信息。
    """
    
    data = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0
    }
    
    response = requests.post(url, headers=headers, json=data)
    if response.status_code == 200:
        sql_text = response.json()['choices'][0]['message']['content'].strip()
        sql_text = sql_text.replace("```sql", "").replace("```", "").strip()
        return sql_text
    else:
        raise Exception(f"LLM API报错: {response.text}")

def run_text2sql(question: str):
    # 1. 语义搜索（找字段）
    query_vector = get_embedding(question)
    conn, cursor = get_db_connection()
    
    sql_search = """
        SELECT table_name, column_name, content
        FROM schema_dict
        ORDER BY embedding <=> %s::vector
        LIMIT 3;
    """
    cursor.execute(sql_search, (query_vector,))
    matched_fields = cursor.fetchall()
    
    # 2. 调用大模型生成 SQL
    generated_sql = generate_sql_with_llm(question, matched_fields)
    print(f"👉 大模型生成的 SQL: {generated_sql}")
    
    # 3. 执行生成的 SQL
    try:
        cursor.execute(generated_sql)
        real_data = cursor.fetchall()
    except Exception as e:
        cursor.close()
        conn.close()
        return {"error": "SQL 执行失败", "generated_sql": generated_sql, "details": str(e)}
    
    cursor.close()
    conn.close()
    
    return {
        "question": question,
        "identified_fields": [f['column_name'] for f in matched_fields],
        "generated_sql": generated_sql,
        "data": real_data
    }