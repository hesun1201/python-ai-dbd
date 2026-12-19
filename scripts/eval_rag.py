# scripts/eval_rag.py
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.rag_qa import run_rag_qa

# 这些问题是刻意设计的——分别"打"文档的各个章节
TEST_QUESTIONS = [
    # 简单字段定位类
    "How do I join the emp table to the bonus table?",
    # 业务规则类（Rule 1 目标：bonus 没有 empno）
    "Write me a SQL to get the bonus of SMITH.",
    # 业务规则类（Rule 2 目标：NULL comm 怎么处理）
    "What is the average commission among all employees?",
    # 业务规则类（Rule 3 目标：headcount 排除 PRESIDENT）
    "How many employees are in each department?",
    # 业务规则类（Rule 4 目标：dept 40 存在但无员工）
    "List all employees in OPERATIONS department.",
    # 跨规则综合
    "What is the total compensation (base + commission) for employees in dept 20?",
    # 边界情况——文档里根本没有的信息
    "What is the salary of the CEO of department 50?",
    # 中文提问，看中英文切换的鲁棒性
    "怎么计算员工的总收入？",
]


def main():
    print(f"Running {len(TEST_QUESTIONS)} evaluation questions...\n")
    for i, q in enumerate(TEST_QUESTIONS, 1):
        print("=" * 80)
        print(f"[{i}/{len(TEST_QUESTIONS)}] Q: {q}")
        print("-" * 80)
        try:
            result = run_rag_qa(q)
            print(f"Retrieved chunks: {result['retrieved_chunks']}")
            print(f"Answer:\n{result['answer']}")
        except Exception as e:
            print(f"ERROR: {e}")
        print()
    for j, pv in enumerate(result.get("retrieved_previews", []), 1):
        print(f"  chunk {j}: {pv}...")
    print("=" * 80)
    print("评测完成。请把输出复制到 docs/week3_metadata/qa_test_log.md 分析出错点。")


if __name__ == "__main__":
    main()