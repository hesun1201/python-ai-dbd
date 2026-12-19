# scripts/load_metadata_doc.py
"""
把 docs/week3_metadata/metadata_spec_en.md 切片、向量化，灌入 metadata_docs 表。
全量重载：每次运行先 TRUNCATE，再 INSERT。
用法（在项目根目录 Python_Learning 下执行）:
    python scripts/load_metadata_doc.py
"""
import re
import sys
from pathlib import Path

# 把项目根目录加入 sys.path，保证无论从哪个目录运行都能 import core 包
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.db import get_db_connection
from core.embedding import get_embedding

DOC_PATH = PROJECT_ROOT / "docs" / "week3_metadata" / "metadata_spec_en.md"
MAX_CHUNK_CHARS = 1500  # 单个 chunk 超过这个长度就再按空行细分


def split_markdown(text: str) -> list[str]:
    """按二级标题（##）切片；一级标题 preamble 合并进第一个 chunk；过长 chunk 再按空行切。
    如果单个段落本身就超过 MAX_CHUNK_CHARS，这个逻辑不会把它再切开——它会原样作为一个 chunk 输出（因为切分单位是"段落"）。代码默认段落不会超长，或者接受这个结果。
    """
    lines = text.splitlines()
    idx = next((i for i, l in enumerate(lines) if l.startswith("## ")), None)
    #将标题和内容分开
    preamble = ""
    if idx is not None:
        preamble = "\n".join(lines[:idx]).strip()
        body = "\n".join(lines[idx:])
    else:
        body = text

    raw_parts = [p.strip() for p in re.split(r"(?m)^(?=#{2,3} )", body) if p.strip()]
    if preamble and raw_parts:
        raw_parts[0] = preamble + "\n\n" + raw_parts[0]

    chunks = []
    for part in raw_parts:
        if len(part) <= MAX_CHUNK_CHARS:
            chunks.append(part)
        else:
            paras = [p.strip() for p in part.split("\n\n") if p.strip()]
            buf = ""
            for p in paras:
                if buf and len(buf) + len(p) + 2 > MAX_CHUNK_CHARS:
                    chunks.append(buf)
                    buf = p
                else:
                    buf = f"{buf}\n\n{p}" if buf else p
            if buf:
                chunks.append(buf)
    # split_markdown 末尾、return 之前
    cleaned = []
    i = 0
    while i < len(chunks):
        body = chunks[i].split("\n", 1)[1].strip() if "\n" in chunks[i] else ""
        if len(body) < 30 and i + 1 < len(chunks):
            chunks[i + 1] = chunks[i] + "\n\n" + chunks[i + 1]
        else:
            cleaned.append(chunks[i])
        i += 1
    return cleaned

def main():
    if not DOC_PATH.exists():
        print(f"[ERROR] 找不到文档: {DOC_PATH}")
        sys.exit(1)

    text = DOC_PATH.read_text(encoding="utf-8")
    chunks = split_markdown(text)
    print(f"[INFO] 文档共 {len(text)} 字符，切成 {len(chunks)} 个 chunk")

    conn, cursor = get_db_connection()
    try:
        # TRUNCATE 在 PG 事务中可回滚：若中途失败，rollback 会恢复旧数据
        cursor.execute("TRUNCATE TABLE metadata_docs RESTART IDENTITY;")
        print("[INFO] 已 TRUNCATE metadata_docs，开始全量重载")

        for i, chunk in enumerate(chunks, 1):
            preview = chunk.replace("\n", " ")[:60]
            print(f"  [{i}/{len(chunks)}] 向量化 {len(chunk)} chars | {preview}...")
            vec = get_embedding(chunk)
            cursor.execute(
                "INSERT INTO metadata_docs (chunk_content, embedding) VALUES (%s, %s::vector);",
                (chunk, vec),
            )

        conn.commit()
        cursor.execute("SELECT COUNT(*) AS cnt FROM metadata_docs;")
        print(f"[OK] 加载完成，metadata_docs 现有 {cursor.fetchone()['cnt']} 行")
    except Exception as e:
        conn.rollback()
        print(f"[ERROR] 加载失败，已回滚: {e}")
        raise
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    main()