import numpy as np
from sentence_transformers import SentenceTransformer


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


class TextEmbeddingModel:

    def __init__(self):
        # Load the pretrained model on CPU
        self.model = SentenceTransformer(
            MODEL_NAME,
            device="cpu"
        )

    def encode(self, texts: list[str]) -> np.ndarray:
        """
        Convert a list of text passages into embeddings.
        """

        if not texts:
            raise ValueError("Cannot generate embeddings for empty text list")

        embeddings = self.model.encode(
            texts,
            batch_size=16,
            show_progress_bar=True,
            convert_to_numpy=True
        )

        return embeddings

    def get_embedding_dimension(self) -> int:
        """
        Return the number of dimensions in each embedding.
        """

        return self.model.get_embedding_dimension()
