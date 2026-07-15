from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import Any, Dict, Optional

from agent import app as agent_app
from database import get_db, Interaction

api = FastAPI()

api.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str
    current_form: Dict[str, Any] = Field(default_factory=dict)
    interaction_id: Optional[str] = None


@api.post("/chat")
def chat(request: ChatRequest, db: Session = Depends(get_db)):
    result = agent_app.invoke({
        "message": request.message,
        "current_form": request.current_form,
    })
    updated_form = result["updated_form"]

    # Find existing interaction row, or create a new one
    if request.interaction_id:
        interaction = db.query(Interaction).filter(
            Interaction.id == request.interaction_id
        ).first()
    else:
        interaction = None

    if interaction is None:
        interaction = Interaction(data=updated_form)
        db.add(interaction)
    else:
        interaction.data = updated_form

    db.commit()
    db.refresh(interaction)

    return {
        "reply": result["reply"],
        "intent": result["intent"],
        "form": updated_form,
        "interaction_id": interaction.id,
    }

@api.get("/interactions/{interaction_id}")
def get_interaction(interaction_id: str, db: Session = Depends(get_db)):
    interaction = db.query(Interaction).filter(Interaction.id == interaction_id).first()
    if not interaction:
        return {"error": "not found"}
    return {"interaction_id": interaction.id, "form": interaction.data}

@api.get("/health")
def health():
    return {"status": "ok"}


app = api