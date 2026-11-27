from app.embeddings.embedding_model import TextEmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.bm25 import BM25Retriever
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.reranker import CrossEncoderReranker
from app.retrieval.query_processor import QueryProcessor
from app.core.document_registry import (
    LEGACY_SOURCE,
    REGISTRY_PATH,
    PRODUCTION_COLLECTION,
    ensure_legacy_record,
    legacy_document_id,
    read_registry,
)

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
        collection_name: str = PRODUCTION_COLLECTION
    ):

        self.top_k = top_k
        self.candidate_k = candidate_k

        # 1. Initialize embedding model
        self.embedding_model = TextEmbeddingModel()

        # 2. Connect to the production Qdrant collection and load exact stored payloads.
        self.vector_store = VectorStore(
            collection_name=collection_name
        )

        self.chunks = self._load_ready_chunks()

        # 3. Build BM25 from the same stored chunk corpus used by dense retrieval.
        self.bm25_retriever = BM25Retriever(self.chunks)

        # 5. Initialize hybrid retrieval
        self.hybrid_retriever = HybridRetriever(
            embedding_model=self.embedding_model,
            vector_store=self.vector_store,
            bm25_retriever=self.bm25_retriever
        )

        # 6. Initialize reranker and query processor
        self.reranker = CrossEncoderReranker()
        self.query_processor = QueryProcessor()

        # 7. Initialize LLM manager
        self.llm = LLMManager()

        # 8. Initialize verification components
        self.claim_extractor = ClaimExtractor(llm=self.llm)
        self.claim_verifier = ClaimVerifier(llm=self.llm)
        self.abstention_controller = AbstentionController()

    def _load_ready_chunks(self) -> list[dict]:
        chunks = self.vector_store.load_chunk_payloads()
        if not chunks:
            raise ValueError("Production Qdrant collection has no chunk payloads.")
        if self.vector_store.collection_name == "research_papers_v2":
            # Frozen evaluation corpus: preserve legacy IDs and avoid production registry bootstrap.
            return chunks
        if self.vector_store.collection_name != PRODUCTION_COLLECTION:
            raise ValueError("BM25 payload loading is configured only for production and frozen evaluation collections.")
        legacy_points = [chunk for chunk in chunks if chunk.get("source") == LEGACY_SOURCE]
        expected_legacy_id = legacy_document_id(LEGACY_SOURCE)
        registry_before = read_registry(REGISTRY_PATH)
        if legacy_points and expected_legacy_id not in registry_before:
            if len(legacy_points) != 38 or any(
                chunk.get("document_id") not in (None, expected_legacy_id)
                for chunk in legacy_points
            ):
                raise ValueError("Legacy Qdrant source does not match the validated 38-point identity mapping.")
            ensure_legacy_record(REGISTRY_PATH, LEGACY_SOURCE, len(legacy_points))
        # Read again after any explicit legacy bootstrap.
        records = read_registry(REGISTRY_PATH)
        ready = {doc_id for doc_id, record in records.items() if record.get("status") == "ready"}
        expected_legacy_id = legacy_document_id(LEGACY_SOURCE)
        legacy_id = expected_legacy_id if expected_legacy_id in records else None
        output = []
        counts_by_document = {}
        for chunk in chunks:
            doc_id = chunk.get("document_id")
            if not doc_id:
                if chunk.get("source") != LEGACY_SOURCE or not legacy_id:
                    raise ValueError("Unregistered Qdrant payload has no document identity.")
                doc_id = legacy_id
                chunk["document_id"] = doc_id
            if doc_id not in records:
                raise ValueError(f"Qdrant document {doc_id} is missing from the registry.")
            if doc_id not in ready:
                raise ValueError(f"Qdrant document {doc_id} is not registered as ready.")
            counts_by_document[doc_id] = counts_by_document.get(doc_id, 0) + 1
            output.append(chunk)
        for doc_id in ready:
            expected_count = records[doc_id].get("chunk_count")
            if expected_count is not None and counts_by_document.get(doc_id, 0) != expected_count:
                raise ValueError(f"Registry/Qdrant chunk count mismatch for document {doc_id}.")
        return output

    def ask(self, question: str, document_ids=None) -> dict:

        if not question.strip():
            raise ValueError("Question cannot be empty")

        if document_ids is None:
            selected_document_ids = None
        else:
            if isinstance(document_ids, (str, bytes)):
                raise TypeError("document_ids must be a collection of document ID strings.")
            try:
                selected_document_ids = tuple(document_ids)
            except TypeError as error:
                raise TypeError("document_ids must be None or a collection of strings.") from error
            if not selected_document_ids:
                raise ValueError("document_ids must not be empty; omit the field to search all documents.")
            if any(not isinstance(value, str) or not value.strip() for value in selected_document_ids):
                raise ValueError("document_ids must contain only non-empty strings.")
            selected_document_ids = tuple(dict.fromkeys(selected_document_ids))

        # Academic query preprocessing
        processed_query = self.query_processor.process(question)

        # Stage 1: Hybrid retrieval
        if selected_document_ids is None:
            candidates = self.hybrid_retriever.search(
                processed_query,
                limit=self.candidate_k,
                dense_limit=self.candidate_k,
                bm25_limit=self.candidate_k
            )
        else:
            candidates = self.hybrid_retriever.search(
                processed_query,
                limit=self.candidate_k,
                dense_limit=self.candidate_k,
                bm25_limit=self.candidate_k,
                document_ids=selected_document_ids,
            )

        # Stage 2: Reranking
        retrieved_chunks = self.reranker.rerank(
            processed_query,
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

                if selected_document_ids is None:
                    evidence_by_claim[claim] = self.bm25_retriever.search(
                        claim,
                        limit=2
                    )
                else:
                    evidence_by_claim[claim] = self.bm25_retriever.search(
                        claim,
                        limit=2,
                        document_ids=selected_document_ids,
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
                    "rerank_score": chunk["rerank_score"],
                    **({"document_id": chunk["document_id"]}
                       if isinstance(chunk.get("document_id"), str) else {})
                }
                for chunk in retrieved_chunks
            ]
        }

    def close(self):
        self.vector_store.close()
