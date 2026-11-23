
from app.generation.rag_pipeline import RAGPipeline


pipeline = RAGPipeline()

try:
    question = "Which machine learning algorithms have been used for fake news detection?"

    result = pipeline.ask(question)

    print("\n" + "=" * 60)
    print("QUESTION:", result["question"])
    print("=" * 60)

    print("\nSTATUS:", result["status"])

    print("\nFINAL ANSWER:")
    print(result["answer"])

    print("\nEXTRACTED CLAIMS:")
    for claim in result["claims"]:
        print("-", claim)

    print("\nCLAIM VERIFICATION:")
    for item in result["verification_results"]:
        print("\nClaim:", item["claim"])
        print("Verdict:", item["verdict"])
        print("Explanation:", item["explanation"])
        print("Evidence:", item["evidence"])

    print("\nABSTENTION:")
    print(result["abstention"])

    if result["verification_error"]:
        print("\nVERIFICATION ERROR:")
        print(result["verification_error"])

finally:
    pipeline.close()
