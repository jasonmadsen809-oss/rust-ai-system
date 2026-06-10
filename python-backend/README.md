# FULLAIAPP - Python FastAPI Backend

Complete multi-agent AI backend with Ollama integration, emotion engine, memory persistence, and multi-agent orchestration.

## Quick Start

### Prerequisites
- Ollama running (locally or on RunPod)
- Python 3.9+
- 7B or 9B model loaded (mistral, neural-chat, etc.)

### Setup on RunPod

```bash
# Navigate to python-backend directory
cd python-backend

# Install dependencies
pip install -r requirements.txt

# Set environment variables
export OLLAMA_URL="http://localhost:11434"
export OLLAMA_MODEL="mistral"

# Start Ollama if not running
ollama serve &

# Pull a model (if not already pulled)
ollama pull mistral

# Run the app
python main.py
```

Server starts on `http://0.0.0.0:8000`

## API Usage

### Test Health
```bash
curl http://localhost:8000/health
```

### Simple Chat
```bash
curl -X POST http://localhost:8000/message \
  -H "Content-Type: application/json" \
  -d '{
    "conversation_id": "test-1",
    "text": "What is the meaning of life?",
    "profile": "jason",
    "mode": "chat",
    "persona": "default"
  }'
```

### Debate Mode
```bash
curl -X POST http://localhost:8000/message \
  -H "Content-Type: application/json" \
  -d '{
    "conversation_id": "test-2",
    "text": "Is remote work better than office work?",
    "profile": "jason",
    "mode": "debate",
    "persona": "default"
  }'
```

### Podcast Mode (Jason + Ocean)
```bash
curl -X POST http://localhost:8000/message \
  -H "Content-Type: application/json" \
  -d '{
    "conversation_id": "test-3",
    "text": "How do I find peace in a chaotic world?",
    "profile": "podcast",
    "mode": "podcast",
    "persona": "therapist"
  }'
```

## Agents

- **jason** - Direct, technical, structured. Senior engineer energy.
- **ocean** - Warm, intuitive, emotionally intelligent.
- **raunchy** - Chaotic, sarcastic, bold. Unfiltered.
- **debater** - Confrontational, witty, takes opposite stance.
- **lawyer** - Hyper-precise, cold, analytical.
- **podcast** - Jason + Ocean co-hosted conversation.

## Modes

- **chat** - Natural conversation.
- **debate** - Multiple agents debate topic.
- **research** - Structured, analytical breakdown.
- **podcast** - Jason and Ocean co-hosted discussion.
- **voice** - Short, punchy for speech.

## Personas

- **default** - Neutral tone.
- **therapist** - Gentle, validating, reflective.
- **coach** - Motivational, goal-focused.
- **villain** - Dramatic, theatrical.
- **comedian** - Funny, sarcastic, humorous.

## Features

✅ **Emotion Engine**: Detects sadness, joy, stress, calm
✅ **Ocean Intervention**: Auto-triggers when frustration > 0.6
✅ **Tone Adaptation**: Adjusts response based on emotions
✅ **Voice Selection**: Auto-picks voice (jason, ocean, raunchy, etc.)
✅ **Memory System**: Long-term (SQLite) + Short-term (in-memory)
✅ **Multi-Agent Debate**: Multiple agents argue different sides
✅ **Podcast Engine**: Jason + Ocean co-hosted format

## Troubleshooting

### Ollama Connection Error
```bash
# Verify Ollama is running
curl http://localhost:11434/api/tags
```

### Model Not Found
```bash
# Pull a model
ollama pull mistral
ollama pull neural-chat
```

### Port Already in Use
```bash
# Kill process on port 8000
lsof -i :8000
kill -9 <PID>
```

## License

MIT
