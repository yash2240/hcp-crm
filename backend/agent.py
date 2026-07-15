import json
import os
import re
from typing import Optional, TypedDict

from dotenv import load_dotenv
from langgraph.graph import END, StateGraph

load_dotenv()

client = None
try:
    from groq import Groq

    api_key = os.getenv("GROQ_API_KEY")
    if api_key:
        client = Groq(api_key=api_key)
except Exception:
    client = None


class AgentState(TypedDict):
    message: str
    current_form: dict
    intent: Optional[str]
    updated_form: Optional[dict]
    reply: Optional[str]


def _fallback_response(system_prompt: str, user_message: str) -> dict:
    prompt_lower = system_prompt.lower()
    message_lower = (user_message or "").lower()

    if "classify the user's message into exactly one intent" in prompt_lower:
        if any(term in message_lower for term in ["search", "find", "look up", "lookup"]):
            return {"intent": "search_hcp"}
        if any(term in message_lower for term in ["follow up", "suggest", "next step", "what should"]):
            return {"intent": "suggest_followups"}
        if any(term in message_lower for term in ["voice note", "so basically", "basically", "rambling", "summarize"]):
            return {"intent": "summarize_voice_note"}
        if any(term in message_lower for term in ["change", "edit", "update", "correct", "actually"]):
            return {"intent": "edit_interaction"}
        return {"intent": "log_interaction"}

    if "extract these fields" in prompt_lower:
        extracted = {}
        name_match = re.search(r"\b(?:dr|doctor)\.?(?:\s+[a-z]+){1,2}", message_lower)
        if name_match:
            name = name_match.group(0).strip()
            name = re.sub(r"\b(and|the|with|of|for)\b", "", name)
            name = " ".join([part for part in name.split() if part not in {"and", "the", "with", "of", "for"}])
            if name:
                name = re.sub(r"^dr\.?\s*", "Dr. ", name, flags=re.IGNORECASE)
                extracted["hcpName"] = name.title()

        sentiment_map = {
            "positive": "Positive",
            "negative": "Negative",
            "neutral": "Neutral",
            "good": "Positive",
            "great": "Positive",
            "bad": "Negative",
        }
        for keyword, value in sentiment_map.items():
            if keyword in message_lower:
                extracted["sentiment"] = value
                break

        if "discussed" in message_lower:
            extracted["topicsDiscussed"] = user_message.strip()

        materials = []
        for marker in ["brochure", "brochures", "deck", "handout", "study", "studies", "article"]:
            if marker in message_lower:
                materials.append(marker)
        if materials:
            extracted["materialsShared"] = materials

        samples = []
        for marker in ["sample", "samples"]:
            if marker in message_lower:
                samples.append(marker)
        if samples:
            extracted["samplesDistributed"] = samples

        return {"extracted_fields": extracted}

    if "return only the new plain values" in prompt_lower:
        changed = {}
        if "name" in message_lower:
            match = re.search(r"\b(?:dr|doctor)\.?(?:\s+[a-z]+){1,2}", message_lower)
            if match:
                name = match.group(0).strip()
                name = re.sub(r"\b(and|the|with|of|for)\b", "", name)
                name = " ".join([part for part in name.split() if part not in {"and", "the", "with", "of", "for"}])
                if name:
                    name = re.sub(r"^dr\.?\s*", "Dr. ", name, flags=re.IGNORECASE)
                    changed["hcpName"] = name.title()
        if any(term in message_lower for term in ["positive", "negative", "neutral"]):
            for keyword, value in {"positive": "Positive", "negative": "Negative", "neutral": "Neutral"}.items():
                if keyword in message_lower:
                    changed["sentiment"] = value
                    break
        return {"changed_fields": changed}

    if "suggest 2-4 concrete follow-up actions" in prompt_lower:
        return {"follow_ups": [
            "Send an updated brochure with the latest clinical evidence.",
            "Schedule a follow-up call next week to confirm next steps.",
        ]}

    if "extract just the person's name" in prompt_lower:
        query = re.sub(r"\b(?:find|search|look up|lookup|for me|can you|please)\b", "", message_lower)
        query = re.sub(r"[^a-z0-9 ]", "", query).strip()
        return {"query": query or ""}

    if "summarize this dictated voice note" in prompt_lower:
        return {"topicsDiscussed": user_message.strip()}

    return {}


def call_llm_json(system_prompt: str, user_message: str) -> dict:
    if client is None:
        return _fallback_response(system_prompt, user_message)

    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        )
        content = response.choices[0].message.content
        parsed = json.loads(content)

        if not isinstance(parsed, dict):
            return _fallback_response(system_prompt, user_message)

        if parsed.get("intent"):
            return parsed
        if parsed.get("extracted_fields") not in (None, {}):
            return parsed
        if parsed.get("changed_fields") not in (None, {}):
            return parsed
        if parsed.get("follow_ups") not in (None, {}):
            return parsed
        if parsed.get("query") not in (None, ""):
            return parsed
        if parsed.get("topicsDiscussed") not in (None, ""):
            return parsed

        return _fallback_response(system_prompt, user_message)
    except Exception:
        return _fallback_response(system_prompt, user_message)


def router(state: AgentState) -> AgentState:
    system_prompt = """Classify the user's message into exactly one intent:

- "log_interaction": a short, direct statement of specific facts about a NEW interaction (name, sentiment, topic, materials) - the details are already organized in the sentence itself.
- "summarize_voice_note": a long, rambling, spoken-style description of a visit (phrases like "so basically", "we talked about", run-on sentences) that needs to be condensed into a clean summary.
- "edit_interaction": correcting/changing a field that was already logged.
- "suggest_followups": asking what to do next / for follow-up suggestions.
- "search_hcp": asking to look up or find a specific HCP by name.

Example: "So basically the visit went well, we talked about dosage concerns..." -> summarize_voice_note
Example: "Met with Dr. Smith, sentiment positive, shared brochures" -> log_interaction

Respond ONLY as JSON: {"intent": "one of the five options above"}"""

    result = call_llm_json(system_prompt, state["message"])
    state["intent"] = result.get("intent", "log_interaction")
    return state


def route_decision(state: AgentState) -> str:
    return state["intent"]


def log_interaction_node(state: AgentState) -> AgentState:
    system_prompt = """Extract these fields ONLY if EXPLICITLY and CLEARLY stated in the message.
Do NOT infer, guess, or generate plausible-sounding values - only extract what is
literally said.

- hcpName (string)
- interactionType (string: "Meeting", "Call", "Email", or "Conference")
- date (string, format YYYY-MM-DD)
- time (string, format HH:MM in 24-hour time)
- attendees (string, comma-separated names of people who attended OTHER than the
  HCP being visited - only include if someone else is explicitly named, e.g. a
  colleague or nurse. Do NOT default this to the HCP's own name.)
- sentiment (string: Positive, Neutral, or Negative)
- topicsDiscussed (string)
- materialsShared (array of strings, e.g. ["brochures", "clinical studies"])
- samplesDistributed (array of strings, e.g. ["Prodo-X 10mg samples"])
- outcomes (string, key agreements or outcomes - only if explicitly described,
  never inferred from sentiment or topic)
- followUpActions (array of strings, e.g. ["Schedule follow-up call", "Send updated brochure"])

CRITICAL: If a field is not mentioned, OMIT the key entirely from your response.
Never write placeholder text like "Not provided", "No evidence found", "N/A", or similar - just leave the key out.
For array fields (materialsShared, samplesDistributed, followUpActions), only include items actually mentioned - do not invent examples.

Respond ONLY as JSON: {"extracted_fields": {...}}"""

    result = call_llm_json(system_prompt, state["message"])
    extracted = result.get("extracted_fields", {})

    updated_form = dict(state["current_form"])

    list_fields = ["materialsShared", "samplesDistributed", "followUpActions"]
    for field in list_fields:
        if field in extracted:
            existing = updated_form.get(field, [])
            new_items = [item for item in extracted[field] if item not in existing]
            updated_form[field] = existing + new_items
            extracted[field] = updated_form[field]

    for key, value in extracted.items():
        if key not in list_fields:
            updated_form[key] = value

    state["updated_form"] = updated_form
    state["reply"] = f"Logged it. Filled in: {', '.join(extracted.keys())}"
    return state


def edit_interaction_node(state: AgentState) -> AgentState:
    current_form = state["current_form"]
    system_prompt = f"""The CURRENT form state is: {current_form}

Return ONLY the new plain values for fields that should change - never
descriptions, never arrows, just the corrected value itself. Only include a field
if the message EXPLICITLY states a change to it - never infer or guess values,
especially for outcomes and attendees.
For array fields (materialsShared, samplesDistributed, followUpActions), only include
NEW items to add - do not repeat items that are already in the current form state.
Respond ONLY as JSON: {{"changed_fields": {{...}}}}"""

    result = call_llm_json(system_prompt, state["message"])
    changed = result.get("changed_fields", {})

    updated_form = dict(current_form)

    list_fields = ["materialsShared", "samplesDistributed", "followUpActions"]
    for field in list_fields:
        if field in changed:
            existing = updated_form.get(field, [])
            new_items = [item for item in changed[field] if item not in existing]
            updated_form[field] = existing + new_items
            changed[field] = updated_form[field]

    for key, value in changed.items():
        if key not in list_fields:
            updated_form[key] = value

    state["updated_form"] = updated_form
    state["reply"] = f"Updated: {', '.join(changed.keys())}"
    return state


def suggest_followups_node(state: AgentState) -> AgentState:
    current_form = state["current_form"]
    system_prompt = f"""Given this logged HCP interaction: {current_form}
Suggest 2-4 concrete follow-up actions a sales rep should take next, based
on the sentiment, topics, and materials shared. Be specific, not generic.
Respond ONLY as JSON: {{"follow_ups": ["...", "..."]}}"""

    result = call_llm_json(system_prompt, state["message"])
    follow_ups = result.get("follow_ups", [])

    updated_form = dict(current_form)
    updated_form["suggestedFollowUps"] = follow_ups

    state["updated_form"] = updated_form
    state["reply"] = "Suggested follow-ups:\n" + "\n".join(f"- {f}" for f in follow_ups)
    return state


MOCK_HCPS = ["Dr. Smith", "Dr. John Carter", "Dr. Anita Rao", "Dr. Priya Sharma"]


def search_hcp_node(state: AgentState) -> AgentState:
    system_prompt = """Extract just the person's name (or name fragment) the user
wants to search for, with no titles or extra words.
Example: "Can you find Dr. Rao for me?" -> {"query": "Rao"}
Respond ONLY as JSON: {"query": "name fragment"}"""

    result = call_llm_json(system_prompt, state["message"])
    query = (result.get("query") or "").strip().lower()

    matches = [name for name in MOCK_HCPS if query in name.lower()] if query else []

    updated_form = dict(state["current_form"])
    if matches:
        updated_form["hcpName"] = matches[0]

    state["updated_form"] = updated_form
    state["reply"] = f"Found: {', '.join(matches)}" if matches else "No matches found."
    return state


def summarize_voice_note_node(state: AgentState) -> AgentState:
    system_prompt = """Summarize this dictated voice note into a concise,
professional 2-3 sentence summary for a CRM's "Topics Discussed" field.
Respond ONLY as JSON: {"topicsDiscussed": "..."}"""

    result = call_llm_json(system_prompt, state["message"])
    summary = result.get("topicsDiscussed", "")

    updated_form = dict(state["current_form"])
    updated_form["topicsDiscussed"] = summary

    state["updated_form"] = updated_form
    state["reply"] = "Summarized your voice note into Topics Discussed."
    return state


graph = StateGraph(AgentState)
graph.add_node("router", router)
graph.add_node("log_interaction", log_interaction_node)
graph.add_node("edit_interaction", edit_interaction_node)
graph.add_node("suggest_followups", suggest_followups_node)
graph.add_node("search_hcp", search_hcp_node)
graph.add_node("summarize_voice_note", summarize_voice_note_node)

graph.set_entry_point("router")
graph.add_conditional_edges(
    "router",
    route_decision,
    {
        "log_interaction": "log_interaction",
        "edit_interaction": "edit_interaction",
        "suggest_followups": "suggest_followups",
        "search_hcp": "search_hcp",
        "summarize_voice_note": "summarize_voice_note",
    },
)
graph.add_edge("log_interaction", END)
graph.add_edge("edit_interaction", END)
graph.add_edge("suggest_followups", END)
graph.add_edge("search_hcp", END)
graph.add_edge("summarize_voice_note", END)

app = graph.compile()