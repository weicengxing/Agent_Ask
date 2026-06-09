from __future__ import annotations

from pathlib import Path

from llama_index.core import Document, Settings, VectorStoreIndex
from llama_index.core.embeddings import MockEmbedding


class RunbookRetriever:
    def __init__(self, runbook_dir: Path):
        self.runbook_dir = runbook_dir
        Settings.embed_model = MockEmbedding(embed_dim=384)
        self.index = VectorStoreIndex.from_documents(self._load_documents())
        self.retriever = self.index.as_retriever(similarity_top_k=2)

    def _load_documents(self) -> list[Document]:
        docs = []
        for path in sorted(self.runbook_dir.glob("*.md")):
            docs.append(
                Document(text=path.read_text(encoding="utf-8"), metadata={"path": str(path)})
            )
        if not docs:
            docs.append(Document(text="No runbooks available.", metadata={"path": "memory://empty"}))
        return docs

    def retrieve(self, query: str) -> list[dict[str, str]]:
        nodes = self.retriever.retrieve(query)
        return [
            {
                "text": node.node.get_content()[:1200],
                "score": f"{node.score:.4f}" if node.score is not None else "n/a",
                "source": node.node.metadata.get("path", "unknown"),
            }
            for node in nodes
        ]
