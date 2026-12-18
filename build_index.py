"""构建课程知识库索引：读取 data/course_materials/*.txt，建立 FAISS 索引。
本项目的 KnowledgeSearch 在首次调用时会自动构建索引；此脚本用于显式预构建与检查。"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools.impl import KnowledgeSearch

if __name__ == "__main__":
    ks = KnowledgeSearch()
    print(f"已索引 {len(ks.docs)} 个文本块")
    for src in ks.names:
        print(" -", src)
