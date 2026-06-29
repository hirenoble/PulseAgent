import unittest

from _helpers import sample_chunks
from pulseagent.config import RetrievalConfig
from pulseagent.embeddings.hashing import HashingEmbedder
from pulseagent.retrieval.retriever import Retriever
from pulseagent.vectorstore.memory import MemoryVectorStore


class TestRetriever(unittest.TestCase):
    def setUp(self):
        self.retriever = Retriever(HashingEmbedder(dim=256), MemoryVectorStore(),
                                   RetrievalConfig(top_k=5, min_score=0.0))
        self.retriever.index(sample_chunks())

    def test_index_count(self):
        self.assertEqual(self.retriever.store_size(), 9)

    def test_retrieval_ranks_relevant_first(self):
        results = self.retriever.retrieve("battery drain", top_k=3)
        self.assertGreater(len(results), 0)
        self.assertIn("battery", results[0].chunk.text.lower())

    def test_scores_descending(self):
        results = self.retriever.retrieve("crash on launch", top_k=5)
        scores = [r.score for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_embedding_is_deterministic(self):
        e = HashingEmbedder(dim=64)
        v1 = e.embed(["a deterministic sentence"])[0]
        v2 = e.embed(["a deterministic sentence"])[0]
        self.assertTrue((v1 == v2).all())


if __name__ == "__main__":
    unittest.main()
