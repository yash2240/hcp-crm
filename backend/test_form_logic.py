import os
import json
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

DEFAULT_FORM = {
    "hcpName": "",
    "sentiment": "Neutral",
    "topicsDiscussed": "",
    "materialsShared": [],
}


def call_llm_json(system_prompt, user_message):
    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
    )
    return json.loads(response.choices[0].message.content)


def log_interaction(message, current_form):
    system_prompt = """Extract these fields if mentioned in the message:
hcpName (string), topicsDiscussed (string), sentiment (Positive/Neutral/Negative),
materialsShared (array of strings). Only include fields with clear evidence.
Respond ONLY as JSON: {"extracted_fields": {...}}"""

    result = call_llm_json(system_prompt, message)
    extracted = result.get("extracted_fields", {})

    updated_form = dict(current_form)
    for key, value in extracted.items():
        updated_form[key] = value
    return updated_form


def edit_interaction(message, current_form):
    system_prompt = f"""The CURRENT form state is: {current_form}

The user is sending a correction. For each field that should change, return
ONLY the new correct value itself - never a description of the change, never
arrows, never "old -> new" text. Just the plain new value.

Example: if the user says "the name was actually Dr. John", return:
{{"changed_fields": {{"hcpName": "Dr. John"}}}}

Respond ONLY as JSON: {{"changed_fields": {{...}}}}"""

    result = call_llm_json(system_prompt, message)
    changed = result.get("changed_fields", {})

    updated_form = dict(current_form)
    for key, value in changed.items():
        updated_form[key] = value
    return updated_form


form = DEFAULT_FORM
print("STEP 1 - empty form:", form)

form = log_interaction(
    "Today I met with Dr. Smith and discussed product X efficacy. The sentiment was positive and I shared the brochures.",
    form,
)
print("\nSTEP 2 - after log_interaction:", form)

form = edit_interaction(
    "Sorry, the name was actually Dr. John and the sentiment was negative.",
    form,
)
print("\nSTEP 3 - after edit_interaction:", form)