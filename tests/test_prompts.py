from app.ingestion.pipeline import ingest_pdf
from app.generation.prompts import build_rag_prompt


# Load and process the research paper
chunks = ingest_pdf("data/raw/Fake news 3 ..pdf")

# Select three passages for testing
retrieved_chunks = chunks[:3]

# User question
question = "Which machine learning algorithms were used to detect fake news?"

# Build the prompt
prompt = build_rag_prompt(question, retrieved_chunks)

# Display the prompt
print(prompt)