import os
import json
from dotenv import load_dotenv
from groq import Groq
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, END

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))


# ---- State definition ----
class AgentState(TypedDict):
    message: str
    current_form: dict
    intent: Optional[str]
    updated_form: Optional[dict]
    reply: Optional[str]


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


# ---- Router node: decides which tool to use ----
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

# ---- Tool nodes ----
def log_interaction_node(state: AgentState) -> AgentState:
    system_prompt = """Extract these fields ONLY if clearly mentioned: hcpName (string),
topicsDiscussed (string), sentiment (Positive/Neutral/Negative), materialsShared (array of strings).

CRITICAL: If a field is not mentioned, OMIT the key entirely from your response.
Never write placeholder text like "Not provided", "No evidence found", "N/A", or similar - just leave the key out.

Respond ONLY as JSON: {"extracted_fields": {...}}"""

    result = call_llm_json(system_prompt, state["message"])
    extracted = result.get("extracted_fields", {})

    updated_form = dict(state["current_form"])
    updated_form.update(extracted)

    state["updated_form"] = updated_form
    state["reply"] = f"Logged it. Filled in: {', '.join(extracted.keys())}"
    return state


def edit_interaction_node(state: AgentState) -> AgentState:
    current_form = state["current_form"]
    system_prompt = f"""The CURRENT form state is: {current_form}

Return ONLY the new plain values for fields that should change - never
descriptions, never arrows, just the corrected value itself.
Respond ONLY as JSON: {{"changed_fields": {{...}}}}"""

    result = call_llm_json(system_prompt, state["message"])
    changed = result.get("changed_fields", {})

    updated_form = dict(current_form)
    updated_form.update(changed)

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


# Mock HCP "database" for now - real DB comes later
MOCK_HCPS = ["Dr. Smith", "Dr. John Carter", "Dr. Anita Rao", "Dr. Priya Sharma"]


def search_hcp_node(state: AgentState) -> AgentState:
    system_prompt = """Extract just the person's name (or name fragment) the user
wants to search for, with no titles or extra words.
Example: "Can you find Dr. Rao for me?" -> {"query": "Rao"}
Respond ONLY as JSON: {"query": "name fragment"}"""

    result = call_llm_json(system_prompt, state["message"])
    query = (result.get("query") or "").strip().lower()

    if query:
        matches = [name for name in MOCK_HCPS if query in name.lower()]
    else:
        matches = []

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


# ---- Build the graph ----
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

# ---- Simulate a scenario that exercises all 5 tools ----
form = {"hcpName": "", "sentiment": "Neutral", "topicsDiscussed": "", "materialsShared": []}

tests = [
    "Today I met with Dr. Smith and discussed product X efficacy. The sentiment was positive and I shared the brochures.",
    "Sorry, the name was actually Dr. John and the sentiment was negative.",
    "What should I do next after this meeting?",
    "Can you find Dr. Rao for me?",
    "So basically the visit went well, we talked about dosage concerns for elderly patients, they seemed cautiously optimistic about switching, and wanted more clinical data before committing.",
]

for i, msg in enumerate(tests, 1):
    result = app.invoke({"message": msg, "current_form": form})
    form = result["updated_form"]
    print(f"\n--- TEST {i} ---")
    print("Message:", msg)
    print("Intent:", result["intent"])
    print("Reply:", result["reply"])
    print("Form now:", form)