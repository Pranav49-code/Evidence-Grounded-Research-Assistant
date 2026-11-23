
from dotenv import load_dotenv
from groq import Groq
import os

load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

model = os.getenv("GROQ_MODEL")

response = client.chat.completions.create(
    model=model,
    messages=[
        {
            "role": "user",
            "content": "Explain what Retrieval-Augmented Generation is in 3 sentences."
        }
    ],
    temperature=0.2
)

print("\nGroq Response:")
print(response.choices[0].message.content)

print("\nModel:", model)
