import faiss
import numpy as np
import os
from .ali_bailian import AliBaiLian

class VectorStore:
    def __init__(self, index_path: str = None):
        self.dimension = 1536  # 阿里百炼embedding维度
        self.index = faiss.IndexFlatL2(self.dimension)
        self.texts = []
        if index_path and os.path.exists(index_path):
            self.load_index(index_path)

    def add_texts(self, texts: list):
        """批量添加文本到向量库"""
        for text in texts:
            embedding = AliBaiLian.get_embedding(text)
            if embedding:
                self.index.add(np.array([embedding], dtype=np.float32))
                self.texts.append(text)

    def search(self, query: str, top_k: int = 3) -> list:
        """检索相关文本"""
        embedding = AliBaiLian.get_embedding(query)
        if not embedding:
            return []
        distances, indices = self.index.search(np.array([embedding], dtype=np.float32), top_k)
        results = []
        for i in indices[0]:
            if i < len(self.texts):
                results.append(self.texts[i])
        return results

    def save_index(self, index_path: str):
        """保存向量索引到文件"""
        faiss.write_index(self.index, index_path)
        # 保存对应文本
        with open(index_path + ".texts", 'w', encoding='utf-8') as f:
            f.write("\n---SPLIT---\n".join(self.texts))

    def load_index(self, index_path: str):
        """从文件加载向量索引"""
        self.index = faiss.read_index(index_path)
        # 加载对应文本
        if os.path.exists(index_path + ".texts"):
            with open(index_path + ".texts", 'r', encoding='utf-8') as f:
                self.texts = f.read().split("\n---SPLIT---\n")
