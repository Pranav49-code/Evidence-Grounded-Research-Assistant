import json
from pathlib import Path

from app.evaluation.metrics import (
    recall_at_k,
    precision_at_k,
    mean_reciprocal_rank
)

from app.generation.rag_pipeline import RAGPipeline


def load_dataset(path):
    questions = []

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                questions.append(json.loads(line))

    return questions


def run_evaluation():

    dataset_path = Path("app/evaluation/dataset.jsonl")
    dataset = load_dataset(dataset_path)

    if not dataset:
        raise ValueError("Evaluation dataset is empty")

    pipeline = RAGPipeline(
        top_k=5,
        candidate_k=10,
        collection_name="research_papers_v2"
    )

    results = []

    try:
        for item in dataset:

            question = item["question"]
            relevant_ids = item["relevant_chunk_ids"]

            # Academic query preprocessing
            processed_query = pipeline.query_processor.process(question)

            # Retrieval only: no LLM API calls
            candidates = pipeline.hybrid_retriever.search(
                query=processed_query,
                limit=pipeline.candidate_k,
                dense_limit=pipeline.candidate_k,
                bm25_limit=pipeline.candidate_k
            )

            retrieved_chunks = pipeline.reranker.rerank(
                query=processed_query,
                documents=candidates,
                top_k=pipeline.top_k
            )

            # Debug Q003 and Q009
            if item["id"] in ["Q003", "Q009"]:

                print("\n--- RETRIEVAL DEBUG ---")
                print("Question ID:", item["id"])
                print("Question:", question)
                print("Relevant chunk IDs:", relevant_ids)

                print("\nRetrieved chunks:")

                for rank, chunk in enumerate(
                    retrieved_chunks, start=1
                ):
                    print(
                        f"Rank {rank}: {chunk['chunk_id']} "
                        f"| Score: {chunk['rerank_score']:.4f}"
                    )

            recall = recall_at_k(
                retrieved_chunks,
                relevant_ids,
                k=5
            )

            precision = precision_at_k(
                retrieved_chunks,
                relevant_ids,
                k=5
            )

            mrr = mean_reciprocal_rank(
                retrieved_chunks,
                relevant_ids
            )

            result = {
                "id": item["id"],
                "question": question,
                "recall@5": recall,
                "precision@5": precision,
                "mrr": mrr
            }

            results.append(result)

            print(f"\nQuestion: {item['id']}")
            print(f"Recall@5:    {recall:.3f}")
            print(f"Precision@5: {precision:.3f}")
            print(f"MRR:         {mrr:.3f}")

    finally:
        pipeline.close()

    # Calculate average metrics
    count = len(results)

    avg_recall = sum(r["recall@5"] for r in results) / count
    avg_precision = sum(r["precision@5"] for r in results) / count
    avg_mrr = sum(r["mrr"] for r in results) / count

    print("\n========== EVALUATION SUMMARY ==========")
    print(f"Total questions: {count}")
    print(f"Average Recall@5:    {avg_recall:.3f}")
    print(f"Average Precision@5: {avg_precision:.3f}")
    print(f"Average MRR:         {avg_mrr:.3f}")


if __name__ == "__main__":
    run_evaluation()
