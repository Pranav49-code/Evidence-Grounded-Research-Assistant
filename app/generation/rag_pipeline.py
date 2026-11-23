from app.ingestion.pipeline import ingest_pdf
from app.embeddings.embedding_model import TextEmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.bm25 import BM25Retriever
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.reranker import CrossEncoderReranker

from app.generation.prompts import build_rag_prompt
from app.generation.llm_manager import LLMManager

from app.verification.claim_extractor import ClaimExtractor
from app.verification.claim_verifier import ClaimVerifier
from app.verification.abstention import AbstentionController


class RAGPipeline:

    def __init__(
        self,
        pdf_path: str = "data/raw/Fake news 3 ..pdf",
        top_k: int = 5,
        candidate_k: int = 10,
        collection_name: str = "research_papers"
    ):

        self.top_k = top_k
        self.candidate_k = candidate_k

        # 1. Load research paper chunks
        self.chunks = ingest_pdf(pdf_path)

        # 2. Initialize embedding model
        self.embedding_model = TextEmbeddingModel()

        # 3. Connect to Qdrant
        self.vector_store = VectorStore(
            collection_name=collection_name
        )

        # 4. Initialize BM25
        self.bm25_retriever = BM25Retriever(self.chunks)

        # 5. Initialize hybrid retrieval
        self.hybrid_retriever = HybridRetriever(
            embedding_model=self.embedding_model,
            vector_store=self.vector_store,
            bm25_retriever=self.bm25_retriever
        )

        # 6. Initialize reranker
        self.reranker = CrossEncoderReranker()

        # 7. Initialize LLM manager
        self.llm = LLMManager()

        # 8. Initialize verification components
        self.claim_extractor = ClaimExtractor()
        self.claim_verifier = ClaimVerifier()
        self.abstention_controller = AbstentionController()

    def ask(self, question: str) -> dict:

        if not question.strip():
            raise ValueError("Question cannot be empty")

        # Stage 1: Hybrid retrieval
        candidates = self.hybrid_retriever.search(
            question,
            limit=self.candidate_k,
            dense_limit=self.candidate_k,
            bm25_limit=self.candidate_k
        )

        # Stage 2: Reranking
        retrieved_chunks = self.reranker.rerank(
            question,
            candidates,
            top_k=self.top_k
        )

        # Stage 3: Generate evidence-grounded answer
        prompt = build_rag_prompt(
            question,
            retrieved_chunks
        )

        generated_answer = self.llm.generate(prompt)

        # Stage 4: Extract factual claims
        claims = []
        verification_results = []
        evidence_by_claim = {}
        verification_error = None

        try:

            claims = self.claim_extractor.extract_claims(
                generated_answer
            )

            # Stage 5: Retrieve evidence for every claim
            # Each claim gets up to 2 evidence chunks.
            evidence_by_claim = {}

            for claim in claims:

                evidence_by_claim[claim] = (
                    self.bm25_retriever.search(
                        claim,
                        limit=2
                    )
                )

            # Stage 6: Verify all claims in ONE batch request
            verification_results = (
                self.claim_verifier.verify_claims(
                    claims,
                    evidence_by_claim
                )
            )

            # Stage 7: Decide whether to abstain
            abstention = self.abstention_controller.should_abstain(
                retrieved_chunks,
                verification_results
            )

        except Exception as error:

            # Fail closed: never present an unverified
            # answer as a verified answer.
            verification_error = str(error)

            abstention = {
                "abstain": True,
                "reason": (
                    "Claim verification could not be completed. "
                    "The answer cannot be presented as verified."
                )
            }

        # Stage 8: Prepare final response
        if abstention["abstain"]:

            final_answer = (
                "I cannot present this answer as fully "
                "evidence-verified.\n\n"
                f"Reason: {abstention['reason']}"
            )

            status = "ABSTAINED"

        else:

            final_answer = generated_answer
            status = "VERIFIED"

        return {

            "question": question,

            "answer": final_answer,

            "generated_answer": generated_answer,

            "status": status,

            "claims": claims,

            "evidence_by_claim": evidence_by_claim,

            "verification_results": verification_results,

            "abstention": abstention,

            "verification_error": verification_error,

            "retrieved_chunks": retrieved_chunks,

            "retrieval_scores": [
                chunk["rerank_score"]
                for chunk in retrieved_chunks
            ],

            "retrieval_details": [
                {
                    "chunk_id": chunk["chunk_id"],
                    "dense_rank": chunk["dense_rank"],
                    "bm25_rank": chunk["bm25_rank"],
                    "rrf_score": chunk["rrf_score"],
                    "rerank_score": chunk["rerank_score"]
                }
                for chunk in retrieved_chunks
            ]
        }

    def close(self):
        self.vector_store.close()
