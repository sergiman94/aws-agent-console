"""FastAPI app exposing the agent as a chat API."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from src.agent.core import Agent

app = FastAPI(title="AWS Agent Console API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

agents: dict[str, Agent] = {}


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


@app.post("/chat")
def chat(request: ChatRequest):
    if request.session_id not in agents:
        agents[request.session_id] = Agent()

    agent = agents[request.session_id]
    response = agent.run(request.message)

    return {"response": response, "session_id": request.session_id}


@app.delete("/session/{session_id}")
def clear_session(session_id: str):
    if session_id in agents:
        del agents[session_id]
    return {"status": "cleared"}
