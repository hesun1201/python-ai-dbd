from fastapi import FastAPI, Query
import psycopg2
import requests
from psycopg2.extras import RealDictCursor
import os
from dotenv import load_dotenv


# 加载 .env 文件
load_dotenv()

# --- 配置区域 --- # 从环境变量读取
SILICONFLOW_API_KEY = os.getenv("SILICONFLOW_API_KEY")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DB_CONN_STRING = os.getenv("DB_CONN_STRING")

app = FastAPI(
    title="AI 数据字典语义搜索接口",
    swagger_ui_parameters={
        "swagger_css_url": "https://cdn.bootcdn.net/ajax/libs/swagger-ui/5.9.0/swagger-ui.css",
        "swagger_js_url": "https://cdn.bootcdn.net/ajax/libs/swagger-ui/5.9.0/swagger-ui-bundle.js"
    }
)


# --- 定义获取向量的函数 ---
def get_embedding(text: str):
    url = "https://api.siliconflow.cn/v1/embeddings"
    headers = {
        "Authorization": f"Bearer {SILICONFLOW_API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": "BAAI/bge-m3",
        "input": text
    }
    response = requests.post(url, headers=headers, json=data)
    if response.status_code == 200:
        return response.json()['data'][0]['embedding']
    else:
        raise Exception(f"API报错: {response.text}")


# ⚠️ 新增：调用大模型生成 SQL 的函数
def generate_sql_with_llm(question: str, matched_fields: list) -> str:
    url = "https://api.deepseek.com/chat/completions"
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json"
    }
    
    # 1. 将检索到的字段拼装成文本上下文
    fields_context = ""
    for f in matched_fields:
        fields_context += f"- 表名: {f['table_name']}, 字段名: {f['column_name']}, 含义: {f['content']}\n"
    
    # 2. 构造 Prompt（提示词）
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
        "model": "deepseek-chat", # 使用对话模型
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0 # 设置为 0 降低随机性，让输出更稳定
    }
    
    response = requests.post(url, headers=headers, json=data)
    if response.status_code == 200:
        sql_text = response.json()['choices'][0]['message']['content'].strip()
        # 清理可能残留的 markdown 标记
        sql_text = sql_text.replace("```sql", "").replace("```", "").strip()
        return sql_text
    else:
        raise Exception(f"LLM API报错: {response.text}")

@app.get("/query_data")
def query_real_data(question: str = Query(..., description="请输入业务问题，比如：查一下大家的收入")):
    # 1. 语义搜索（找字段）
    query_vector = get_embedding(question)
    conn = psycopg2.connect(DB_CONN_STRING)
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    sql_search = """
        SELECT table_name, column_name, content
        FROM schema_dict
        ORDER BY embedding <=> %s::vector
        LIMIT 3;
    """
    cursor.execute(sql_search, (query_vector,))
    matched_fields = cursor.fetchall()
    
    # 2. 调用大模型生成 SQL（替代之前的手工拼装）
    generated_sql = generate_sql_with_llm(question, matched_fields)
    print(f"👉 大模型生成的 SQL: {generated_sql}") # 在终端打印出来方便你观察
    
    # 3. 执行生成的 SQL 查真实数据
    try:
        cursor.execute(generated_sql)
        real_data = cursor.fetchall()
    except Exception as e:
        # 如果大模型写错了 SQL，捕获异常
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

@app.get("/")
def read_root():
    return {"message": "AI 语义搜索服务已启动，请访问 /docs 测试"}