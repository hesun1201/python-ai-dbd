import psycopg2
import requests
import json
import os
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()

# --- 配置区域 ---
SILICONFLOW_API_KEY = os.getenv("SILICONFLOW_API_KEY")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DB_CONN_STRING = os.getenv("DB_CONN_STRING") # 从环境变量读取

# 2. 模拟 10 条业务字段（你可以扩充到 50-100 条）
oracle_fields = [
    {"table": "EMP", "field": "EMPNO", "desc": "员工编号"},
    {"table": "EMP", "field": "SAL", "desc": "员工的月薪"},
    {"table": "EMP", "field": "COMM", "desc": "员工的奖金/提成"},
    {"table": "DEPT", "field": "DNAME", "desc": "部门名称"},
    {"table": "DEPT", "field": "LOC", "desc": "部门所在地"},
    {"table": "EMP", "field": "HIREDATE", "desc": "员工入职日期"},
    {"table": "EMP", "field": "JOB", "desc": "员工岗位/职位"},
    {"table": "BONUS", "field": "BONUS_AMT", "desc": "年度特殊奖金金额"},
    {"table": "ORDERS", "field": "ORDER_DATE", "desc": "订单生成时间"},
    {"table": "CUSTOMERS", "field": "CUST_NAME", "desc": "客户姓名"}
]

# 3. 定义一个调用 DeepSeek Embedding API 的函数
def get_embedding(text):
    url = "https://api.siliconflow.cn/v1/embeddings"  # 新的 URL
    headers = {
        "Authorization": f"Bearer {SILICONFLOW_API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": "BAAI/bge-m3",  # 新的模型名
        "input": text
    }
    response = requests.post(url, headers=headers, json=data)
    if response.status_code == 200:
        # 提取 1024 维向量
        return response.json()['data'][0]['embedding']
    else:
        print(f"API报错: {response.text}")
        return None

# 4. 连接数据库并执行数据插入
def main():
    conn = psycopg2.connect(DB_CONN_STRING)
    cursor = conn.cursor()
    
    # 先清空之前的假数据，重建表
    cursor.execute("DROP TABLE IF EXISTS schema_dict;")
    # 注意：这里维度改成了 1536
    cursor.execute("""
        CREATE TABLE schema_dict (
            id bigserial PRIMARY KEY,
            table_name varchar(100),
            column_name varchar(100),
            content text,
            embedding vector(1024)
        );
    """)
    conn.commit()
    
    print("表 schema_dict 创建成功，开始向量化...")
    
    # 循环处理每一条字段
    for item in oracle_fields:
        text_to_embed = f"{item['table']}表的{item['field']}字段，含义是：{item['desc']}"
        print(f"正在向量化: {text_to_embed}")
        
        vector = get_embedding(text_to_embed)
        
        if vector:
            # 插入 PostgreSQL (psycopg2 会自动处理列表类型转换为向量)
            cursor.execute(
                "INSERT INTO schema_dict (table_name, column_name, content, embedding) VALUES (%s, %s, %s, %s)",
                (item['table'], item['field'], item['desc'], vector)
            )
            conn.commit()
            
    cursor.close()
    conn.close()
    print("全部处理完成！")

if __name__ == "__main__":
    main()