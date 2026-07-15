import os
import json
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

user_message = "Today I met with Dr. Smith and discussed product X efficacy. The sentiment was positive and I shared the brochures."

system_prompt = """You extract structured data from a sales rep's message about a
healthcare professional (HCP) interaction. Extract these fields if mentioned:
- hcpName (string)
- topicsDiscussed (string)
- sentiment (one of: Positive, Neutral, Negative)
- materialsShared (array of strings)

Only include fields you found evidence for. Respond ONLY with a JSON object
like: {"extracted_fields": {...}}
"""

response = client.chat.completions.create(
    model="llama-3.1-8b-instant",
    response_format={"type": "json_object"},
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ],
)

raw_text = response.choices[0].message.content
print("RAW OUTPUT:")
print(raw_text)

parsed = json.loads(raw_text)
print("\nPARSED PYTHON DICT:")
print(parsed)