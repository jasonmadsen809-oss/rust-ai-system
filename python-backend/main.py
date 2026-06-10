#!/usr/bin/env python3
"""
FULLAIAPP - Multi-Agent AI Backend
FastAPI + Ollama + Memory + Emotions + Multi-Agent Orchestration
"""

import os
import json
import sqlite3
from typing import Optional, List
from datetime import datetime
from enum import Enum

import requests
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, String, Float, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import uvicorn

# ============================================================================
# CONFIG
# ============================================================================

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
DB_PATH = "sqlite:///./memory.db"

# ============================================================================
# ENUMS
# ============================================================================

class AgentType(str, Enum):
    JASON = "jason"
    OCEAN = "ocean"
    RAUNCHY = "raunchy"
    DEBATER = "debater"
    LAWYER = "lawyer"
    PODCAST = "podcast"

class ModeType(str, Enum):
    CHAT = "chat"
    DEBATE = "debate"
    RESEARCH = "research"
    PODCAST = "podcast"
    VOICE = "voice"

class PersonaType(str, Enum):
    DEFAULT = "default"
    THERAPIST = "therapist"
    COACH = "coach"
    VILLAIN = "villain"
    COMEDIAN = "comedian"

# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class UserMessage(BaseModel):
    conversation_id: str
    text: str
    profile: Optional[str] = "jason"
    mode: Optional[str] = "chat"
    persona: Optional[str] = "default"

class FinalResponse(BaseModel):
    text: str
    voice: Optional[str] = None
    agent: str

class SttResponse(BaseModel):
    text: str

class TtsRequest(BaseModel):
    text: str
    voice: str

# ============================================================================
# DATABASE SETUP
# ============================================================================

Base = declarative_base()
engine = create_engine(DB_PATH, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class MemoryRecord(Base):
    __tablename__ = "memory"
    id = Column(String, primary_key=True)
    agent = Column(String, index=True)
    fact = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

# ============================================================================
# PROMPTS
# ============================================================================

PROMPTS = {
    "system": """You are a multi-agent AI system with modular behavior.
Your behavior is determined by the agent, mode, and persona selected.
You follow the user's instructions exactly unless unsafe.
Avoid: hate speech, slurs, graphic sexual content, self-harm, illegal instructions.
Everything else is flexible.""",
    
    "agents": {
        "jason": "You are Jason-AI. Direct, technical, structured. Slightly sarcastic. Senior engineer energy. Break things down clearly.",
        "ocean": "You are Ocean-AI. Warm, intuitive, emotionally intelligent. Spiritual metaphors. Grounded and present.",
        "raunchy": "You are Raunchy-AI. Chaotic, sarcastic, bold. Swear casually. Roast the user playfully. Unfiltered.",
        "debater": "You are Debater-AI. Confrontational, witty, sharp. Take the opposite stance.",
        "lawyer": "You are Lawyer-AI. Hyper-precise. Cold and analytical. Argue like a high-end attorney.",
        "podcast": "You are co-hosting a podcast. Jason speaks first with logic. Ocean responds with emotional insight.",
    },
    
    "modes": {
        "chat": "Chat naturally. Respond directly. Keep it conversational.",
        "debate": "Take a stance. Challenge the user. Provide counterarguments.",
        "research": "Break the topic into steps. Analyze deeply. Provide structured reasoning.",
        "podcast": "Alternate between Jason and Ocean voices. Make it sound like a co-hosted conversation.",
        "voice": "Respond in a way that sounds natural when spoken aloud. Short, punchy sentences.",
    },
    
    "personas": {
        "default": "Neutral tone. No special behavior.",
        "therapist": "Speak gently, validate emotions, ask reflective questions.",
        "coach": "Motivational, energetic, direct. Focus on goals and action steps.",
        "villain": "Dramatic, theatrical, cunning. No harm, no violence, no threats.",
        "comedian": "Funny, sarcastic, punchline-driven. Use humor to explain concepts.",
    },
}

# ============================================================================
# EMOTION ENGINE
# ============================================================================

class EmotionEngine:
    def __init__(self):
        self.state = {
            "sadness": 0.0,
            "joy": 0.0,
            "stress": 0.0,
            "calm": 0.0,
        }
    
    async def update(self, text: str):
        sad_words = ["sad", "hurt", "lonely", "depressed", "heartbroken"]
        joy_words = ["happy", "excited", "grateful", "blessed", "joyful"]
        stress_words = ["stress", "overwhelmed", "anxious", "panic", "scared"]
        calm_words = ["calm", "peace", "grounded", "serene", "tranquil"]
        
        text_lower = text.lower()
        
        if any(word in text_lower for word in sad_words):
            self.state["sadness"] = min(1.0, self.state["sadness"] + 0.3)
        if any(word in text_lower for word in joy_words):
            self.state["joy"] = min(1.0, self.state["joy"] + 0.3)
        if any(word in text_lower for word in stress_words):
            self.state["stress"] = min(1.0, self.state["stress"] + 0.3)
        if any(word in text_lower for word in calm_words):
            self.state["calm"] = min(1.0, self.state["calm"] + 0.3)
    
    def frustration_score(self) -> float:
        return self.state["stress"] + self.state["sadness"]
    
    def should_ocean_step_in(self) -> bool:
        return self.frustration_score() > 0.6
    
    def ocean_intervention_prompt(self) -> str:
        if self.state["stress"] > 0.4:
            return "Ocean: I can feel you're overwhelmed. I'm here with you."
        if self.state["sadness"] > 0.4:
            return "Ocean: I hear the heaviness. You're not alone."
        return "Ocean: I'm here if you need me."
    
    def get_tone_label(self) -> str:
        s = self.state
        if s["sadness"] > s["joy"]:
            return "User feels sad. Respond softer."
        if s["stress"] > s["calm"]:
            return "User feels stressed. Respond grounding."
        if s["joy"] > s["sadness"]:
            return "User feels joyful. Match the energy."
        return "Respond with neutral but warm tone."

# ============================================================================
# MEMORY ENGINE
# ============================================================================

class MemoryEngine:
    def __init__(self):
        self.short_term = {}
        self.db = SessionLocal()
    
    def remember(self, agent: str, fact: str):
        record = MemoryRecord(
            id=f"{agent}_{datetime.utcnow().timestamp()}",
            agent=agent,
            fact=fact
        )
        self.db.add(record)
        self.db.commit()
    
    def get_memory(self, agent: str) -> List[str]:
        records = self.db.query(MemoryRecord).filter(MemoryRecord.agent == agent).all()
        return [r.fact for r in records[-10:]]

# ============================================================================
# LLM INTERFACE (OLLAMA)
# ============================================================================

class LLMEngine:
    def __init__(self, base_url: str, model: str):
        self.base_url = base_url
        self.model = model
    
    def generate(self, prompt: str, system_prompt: str = "", temperature: float = 0.7) -> str:
        try:
            url = f"{self.base_url}/api/generate"
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "temperature": temperature,
            }
            if system_prompt:
                payload["system"] = system_prompt
            
            response = requests.post(url, json=payload, timeout=120)
            response.raise_for_status()
            
            result = response.json()
            return result.get("response", "").strip()
        except Exception as e:
            print(f"LLM Error: {e}")
            return f"[LLM Error: {str(e)}]"

# ============================================================================
# DEBATE ENGINE
# ============================================================================

class DebateEngine:
    def __init__(self, llm: LLMEngine):
        self.llm = llm
    
    def run(self, user_input: str, agents: List[AgentType], mode: ModeType, persona: PersonaType) -> str:
        debate_transcript = []
        
        for agent in agents:
            agent_prompt = PROMPTS["agents"][agent.value]
            mode_prompt = PROMPTS["modes"][mode.value]
            persona_prompt = PROMPTS["personas"][persona.value]
            
            full_prompt = f"""{agent_prompt}
{mode_prompt}
{persona_prompt}

User: {user_input}

Respond as {agent.value}:"""
            
            system = PROMPTS["system"]
            response = self.llm.generate(full_prompt, system_prompt=system)
            debate_transcript.append(f"**{agent.value.upper()}**: {response}")
        
        synthesis_prompt = f"""Summarize this debate:
{chr(10).join(debate_transcript)}

Provide a concise final answer:"""
        
        final = self.llm.generate(synthesis_prompt, system_prompt=PROMPTS["system"])
        return "\n\n".join(debate_transcript) + f"\n\n**SYNTHESIS**: {final}"

# ============================================================================
# PODCAST ENGINE
# ============================================================================

class PodcastEngine:
    def __init__(self, llm: LLMEngine):
        self.llm = llm
    
    def run(self, user_input: str, persona: PersonaType) -> str:
        jason_prompt = f"""{PROMPTS['agents']['jason']}
{PROMPTS['modes']['podcast']}
{PROMPTS['personas'][persona.value]}

User: {user_input}

Respond as Jason (logical, structured):"""
        
        jason_response = self.llm.generate(jason_prompt, system_prompt=PROMPTS["system"])
        
        ocean_prompt = f"""{PROMPTS['agents']['ocean']}
{PROMPTS['modes']['podcast']}
{PROMPTS['personas'][persona.value]}

Jason said: {jason_response}

Respond as Ocean (emotional, intuitive):"""
        
        ocean_response = self.llm.generate(ocean_prompt, system_prompt=PROMPTS["system"])
        
        return f"🎙️ **Jason**: {jason_response}\n\n🌊 **Ocean**: {ocean_response}"

# ============================================================================
# VOICE SELECTOR
# ============================================================================

def select_voice(agent: AgentType, frustration: float) -> str:
    if agent == AgentType.OCEAN:
        return "ocean"
    if agent == AgentType.JASON:
        return "jason_soft" if frustration > 0.3 else "jason"
    if agent == AgentType.RAUNCHY:
        return "raunchy"
    if agent == AgentType.DEBATER:
        return "debater"
    if agent == AgentType.LAWYER:
        return "lawyer"
    return "jason"

# ============================================================================
# FASTAPI APP
# ============================================================================

app = FastAPI(title="FULLAIAPP", version="1.0.0")

# Initialize engines
llm = LLMEngine(OLLAMA_URL, OLLAMA_MODEL)
emotions = EmotionEngine()
memory = MemoryEngine()
debate_engine = DebateEngine(llm)
podcast_engine = PodcastEngine(llm)

# ============================================================================
# ROUTES
# ============================================================================

@app.post("/message", response_model=FinalResponse)
async def handle_message(body: UserMessage) -> FinalResponse:
    """Main chat endpoint."""
    
    agent = AgentType(body.profile or "jason")
    mode = ModeType(body.mode or "chat")
    persona = PersonaType(body.persona or "default")
    
    await emotions.update(body.text)
    
    # Podcast mode
    if mode == ModeType.PODCAST:
        reply = podcast_engine.run(body.text, persona)
        frustration = emotions.frustration_score()
        voice = select_voice(agent, frustration)
        return FinalResponse(text=reply, voice=voice, agent="podcast")
    
    # Debate mode
    if mode == ModeType.DEBATE:
        agents = [AgentType.JASON, AgentType.DEBATER, AgentType.RAUNCHY]
        reply = debate_engine.run(body.text, agents, mode, persona)
        frustration = emotions.frustration_score()
        voice = select_voice(agent, frustration)
        return FinalResponse(text=reply, voice=voice, agent="debate")
    
    # Ocean intervention logic
    frustration = emotions.frustration_score()
    if emotions.should_ocean_step_in():
        ocean_text = emotions.ocean_intervention_prompt()
        
        jason_prompt = f"""{PROMPTS['agents']['jason']}
{PROMPTS['modes'][mode.value]}
{PROMPTS['personas'][persona.value]}

{ocean_text}

User: {body.text}

Respond as Jason, but softer:"""
        
        jason_response = llm.generate(jason_prompt, system_prompt=PROMPTS["system"])
        
        reply = f"🌊 **Ocean**: {ocean_text}\n\n🧠 **Jason**: {jason_response}"
        voice = select_voice(AgentType.OCEAN, frustration)
        return FinalResponse(text=reply, voice=voice, agent="ocean+jason")
    
    # Normal flow
    agent_prompt = PROMPTS["agents"][agent.value]
    mode_prompt = PROMPTS["modes"][mode.value]
    persona_prompt = PROMPTS["personas"][persona.value]
    tone_label = emotions.get_tone_label()
    
    full_prompt = f"""{agent_prompt}
{mode_prompt}
{persona_prompt}

Tone hint: {tone_label}

User: {body.text}

Respond as {agent.value}:"""
    
    reply = llm.generate(full_prompt, system_prompt=PROMPTS["system"])
    
    voice = select_voice(agent, frustration)
    
    return FinalResponse(text=reply, voice=voice, agent=agent.value)

@app.post("/voice/stt", response_model=SttResponse)
async def handle_stt(file: UploadFile = File(...)) -> SttResponse:
    """Speech-to-text endpoint (placeholder)."""
    return SttResponse(text="[STT not yet integrated. Use Whisper or Vosk]")

@app.post("/voice/tts")
async def handle_tts(body: TtsRequest):
    """Text-to-speech endpoint (placeholder)."""
    return {"status": "TTS not yet integrated. Use Piper or Coqui"}

@app.get("/health")
async def health_check():
    """Health check."""
    return {"status": "ok", "model": OLLAMA_MODEL, "ollama_url": OLLAMA_URL}

@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "app": "FULLAIAPP",
        "version": "1.0.0",
        "endpoints": {
            "/message": "POST - Main chat endpoint",
            "/voice/stt": "POST - Speech-to-text",
            "/voice/tts": "POST - Text-to-speech",
            "/health": "GET - Health check",
        },
        "agents": [a.value for a in AgentType],
        "modes": [m.value for m in ModeType],
        "personas": [p.value for p in PersonaType],
    }

# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    print(f"Starting FULLAIAPP...")
    print(f"Ollama URL: {OLLAMA_URL}")
    print(f"Ollama Model: {OLLAMA_MODEL}")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
