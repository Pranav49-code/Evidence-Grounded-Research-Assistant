
from app.generation.rag_pipeline import RAGPipeline


rag = RAGPipeline(
    top_k=5,
    candidate_k=10
)

try:
    question = "Which machine learning algorithms were used to detect fake news?"

    result = rag.ask(question)

    print("\nQuestion:")
    print(result["question"])

    print("\nGenerated Answer:")
    print(result["answer"])

    print("\nFinal Retrieved Evidence:")

    for chunk in result["retrieved_chunks"]:
        print("\n-------------------------")
        print(f"Source: {chunk['source']}")
        print(f"Page: {chunk['page_number']}")
        print(f"Chunk ID: {chunk['chunk_id']}")
        print(f"RRF Score: {chunk['rrf_score']:.6f}")
        print(f"Rerank Score: {chunk['rerank_score']:.4f}")
        print(f"Text: {chunk['text']}")

finally:
    rag.close()
