from app.generation.llm import GeminiLLM


llm = GeminiLLM()

response = llm.generate(
    "Explain Retrieval-Augmented Generation in two sentences."
)

print("\nGemini response:")
print(response)