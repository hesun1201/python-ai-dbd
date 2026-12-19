# api/main.py
from fastapi import FastAPI, Query
from services.text2sql import run_text2sql
from services.rag_qa import run_rag_qa

app = FastAPI(
    title="AI 数据字典语义搜索接口",
    swagger_ui_parameters={
        "swagger_css_url": "https://cdn.bootcdn.net/ajax/libs/swagger-ui/5.9.0/swagger-ui.css",
        "swagger_js_url": "https://cdn.bootcdn.net/ajax/libs/swagger-ui/5.9.0/swagger-ui-bundle.js"
    }
)

@app.get("/query_data")
def query_real_data(question: str = Query(..., description="请输入业务问题，比如：查一下大家的收入")):
    # 直接调用 service 层的函数，一行搞定！
    result = run_text2sql(question)
    return result

@app.get("/ask_metadata")
def ask_metadata(question: str = Query(..., description="RAG: 基于英文元数据文档回答问题")):
    return run_rag_qa(question)

@app.get("/")
def read_root():
    return {"message": "AI 语义搜索服务已启动，请访问 /docs 测试"}