# AI Council

**Extract deeper insights from LLMs through structured multi-agent debate.**

AI Council is an open-source system that orchestrates AI experts to debate complex questions, challenging each other's assumptions and synthesizing stronger conclusions through adversarial reasoning.

## The Problem

Large Language Models often provide generic, surface-level answers. When asked about complex topics:

- They default to consensus views
- They rarely challenge their own assumptions  
- They miss edge cases and alternative perspectives
- Single responses lack the depth that comes from intellectual friction

**Solution**: AI Council simulates a structured debate where multiple AI experts with different perspectives argue, critique, and refine ideas across multiple rounds. A judge then synthesizes the strongest arguments into a final verdict.

This approach extracts deeper knowledge by forcing LLMs to:
- Defend positions against counterarguments
- Consider perspectives they might otherwise ignore
- Build on and refine each other's insights
- Surface hidden assumptions and biases

## Features

- **Multi-Expert Debate**: Dynamically creates diverse AI experts with unique perspectives, personalities, and areas of focus
- **Sequential Debate Rounds**: Experts debate in randomized order, responding to and building on previous arguments
- **Real-time Visualization**: Canvas-based UI showing the complete debate flow with animated nodes and connections
- **Multiple LLM Providers**: Supports OpenAI, Anthropic/Groq, Google AI, and Cohere
- **Customizable Prompts**: Override default orchestrator and judge system prompts
- **Export**: Download complete debate transcripts as Markdown
- **Parallel Processing**: Opening and closing statements run concurrently for faster results

## Demo

```
User Question: "Should I use React or Vue for my next project?"

AI Council Response:
┌─────────────────────────────────────────────────────────────┐
│ ORCHESTRATOR                                                │
│ Creates 3 experts:                                          │
│  - Performance Advocate (focus: bundle size, runtime)      │
│  - Developer Experience Expert (focus: DX, ecosystem)      │
│  - Enterprise Architect (focus: scalability, hiring)       │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│   Expert 1   │  │   Expert 2   │  │   Expert 3   │
│  (Opening)   │  │  (Opening)   │  │  (Opening)   │
└──────────────┘  └──────────────┘  └──────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│                    ROUND 1 DEBATE                           │
│  Expert 2 → Expert 1 → Expert 3 (randomized order)         │
│  Each responds to previous arguments                        │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│                    ROUND 2 DEBATE                           │
│  Expert 1 → Expert 3 → Expert 2                             │
│  Deeper engagement with counterarguments                    │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│   Expert 1   │  │   Expert 2   │  │   Expert 3   │
│  (Closing)   │  │  (Closing)   │  │  (Closing)   │
└──────────────┘  └──────────────┘  └──────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│                        JUDGE                                │
│ Synthesizes all arguments into final verdict with:          │
│  - Decision/Recommendation                                 │
│  - Areas of consensus                                      │
│  - Key insights from debate                                │
│  - Actionable next steps                                   │
└─────────────────────────────────────────────────────────────┘
```

## Installation

### Prerequisites

- Python 3.10+
- pip or uv package manager
- At least one LLM API key

### 1. Clone Repository

```bash
git clone https://github.com/yourusername/ai-council.git
cd ai-council
```

### 2. Install Dependencies

Using pip:
```bash
pip install -r requirements.txt
```

Using uv (faster):
```bash
uv pip install -r requirements.txt
```

### 3. Configure Environment

Create `.env` file in the project root:

```bash
# At least one provider is required
GROQ_API_KEY=gsk_xxx           # Get free at console.groq.com
OPENAI_API_KEY=sk-xxx          # Get at platform.openai.com
ANTHROPIC_API_KEY=sk-ant-xxx   # Get at console.anthropic.com
GOOGLE_API_KEY=xxx             # Get at aistudio.google.com
COHERE_API_KEY=xxx             # Get at dashboard.cohere.ai
```

## Quick Start

### Start Backend Server

```bash
cd backend
python main.py
```

Or with uvicorn directly:
```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

### Open Frontend

Simply open `index.html` in your browser:
```bash
# On Linux
xdg-open index.html

# On macOS
open index.html

# On Windows
start index.html
```

Or serve it locally:
```bash
python -m http.server 3000
# Then open http://localhost:3000
```

## Usage

### Via Web UI

1. Enter your question in the input panel
2. Configure:
   - **Experts**: Number of AI experts (2-5)
   - **Rounds**: Number of debate rounds (1-5)
   - **Provider**: LLM provider (Groq, OpenAI, etc.)
   - **Model**: Specific model to use
3. Click "Start Council"
4. Watch the real-time debate visualization
5. Review the judge's final verdict
6. Export as Markdown for future reference

### Via API

```python
import requests
import json

# Start a council session
response = requests.post('http://localhost:8000/api/council/start', json={
    'question': 'What is the best approach to learn machine learning?',
    'num_experts': 3,
    'num_rounds': 2,
    'provider': 'groq',
    'model': 'llama-3.3-70b-versatile'
})

session = response.json()
session_id = session['session_id']

# Stream events
import sseclient

stream = requests.get(
    f'http://localhost:8000/api/council/{session_id}/stream',
    stream=True
)

client = sseclient.SSEClient(stream)

for event in client.events():
    data = json.loads(event.data)
    print(f"{event.event}: {data}")
    
    if event.event == 'session_done':
        break

# Get final export
export = requests.get(f'http://localhost:8000/api/council/{session_id}/export')
print(export.json()['markdown'])
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                          FRONTEND                                │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                    Canvas Visualization                  │    │
│  │  - Real-time node rendering (input, orchestrator,       │    │
│  │    experts, debate, verdict)                            │    │
│  │  - Animated connections and transitions                  │    │
│  │  - Event queue for sequential processing                │    │
│  └─────────────────────────────────────────────────────────┘    │
└───────────────────────────┬─────────────────────────────────────┘
                            │ SSE (Server-Sent Events)
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                         BACKEND                                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐     │
│  │   FastAPI   │  │  Pipeline   │  │   LLM Gateway       │     │
│  │   Server    │──│   Engine    │──│                     │     │
│  │             │  │             │  │  ┌───────────────┐  │     │
│  │  /api/...   │  │ Orchestrator│  │  │    Groq       │  │     │
│  │             │  │     ↓       │  │  │    OpenAI     │  │     │
│  │  Session    │  │  Experts    │  │  │    Anthropic  │  │     │
│  │  Management │  │     ↓       │  │  │    Google     │  │     │
│  │             │  │   Judge     │  │  │    Cohere     │  │     │
│  └─────────────┘  └─────────────┘  │  └───────────────┘  │     │
│                                     └─────────────────────┘     │
└─────────────────────────────────────────────────────────────────┘
```

## Pipeline Flow

```
1. ORCHESTRATOR
   ├─ Analyzes the user's question
   ├─ Identifies topic, goal, and key considerations
   └─ Creates N diverse experts with:
      - Unique names and icons
      - Distinct personalities
      - Specific areas of focus
      - Initial stances on the topic

2. ROUND 0: OPENING STATEMENTS (Parallel)
   ├─ All experts generate initial positions
   └─ Run concurrently for speed

3. ROUNDS 1-N: DEBATE (Sequential)
   ├─ For each round:
   │  ├─ Generate randomized speaking order
   │  └─ Each expert:
   │     ├─ Reviews all previous arguments
   │     ├─ Responds to counterarguments
   │     └─ Strengthens or revises position
   └─ Debate deepens with each round

4. CLOSING STATEMENTS (Parallel)
   ├─ All experts state final positions
   └─ Reflect on how debate changed views

5. JUDGE
   ├─ Reviews entire debate history
   ├─ Identifies:
   │  - Areas of consensus
   │  - Key insights and breakthroughs
   │  - Strongest arguments
   └─ Renders final verdict with:
      - Clear decision/recommendation
      - Summary for user
      - Actionable next steps
```

## API Reference

### POST /api/council/start

Start a new council session.

**Request:**
```json
{
  "question": "string (required)",
  "num_experts": 3,
  "num_rounds": 2,
  "provider": "groq",
  "model": "llama-3.3-70b-versatile",
  "orchestrator_prompt": "string (optional)",
  "judge_prompt": "string (optional)"
}
```

**Response:**
```json
{
  "session_id": "uuid",
  "status": "created",
  "created_at": "2024-01-15T10:30:00Z"
}
```

### GET /api/council/{session_id}/stream

Server-Sent Events stream for real-time updates.

**Event Types:**
- `orchestrator_start` - Orchestrator begins analysis
- `orchestrator_done` - Experts created
- `round_start` - Debate round begins
- `expert_start` - Expert begins response
- `expert_done` - Expert response complete
- `expert_error` - Expert encountered error
- `round_done` - Round complete
- `closing_start` - Closing statements begin
- `closing_done` - Closing complete
- `judge_start` - Judge begins analysis
- `judge_done` - Verdict ready
- `session_done` - Session complete
- `error` - Pipeline error

### GET /api/council/{session_id}/status

Get current session status.

### GET /api/council/{session_id}/messages

Get all debate messages.

### GET /api/council/{session_id}/export

Export session as Markdown.

### GET /api/providers

List available providers and models.

### GET /api/prompts/defaults

Get default system prompts.

## Configuration

### Custom Prompts

Override default prompts for specific use cases:

```javascript
// In Advanced Settings modal
orchestrator_prompt: "You are creating experts for a technical debate..."
judge_prompt: "You are a senior engineer making a final decision..."
```

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `GROQ_API_KEY` | Groq API key | One provider required |
| `OPENAI_API_KEY` | OpenAI API key | |
| `ANTHROPIC_API_KEY` | Anthropic API key | |
| `GOOGLE_API_KEY` | Google AI API key | |
| `COHERE_API_KEY` | Cohere API key | |

### Supported Models

**Groq (Free Tier Available)**
- llama-3.3-70b-versatile
- llama-3.1-8b-instant
- mixtral-8x7b-32768
- gemma2-9b-it

**OpenAI**
- gpt-4o
- gpt-4o-mini
- gpt-4-turbo

**Anthropic**
- claude-3-5-sonnet
- claude-3-opus
- claude-3-haiku

**Google**
- gemini-pro
- gemini-1.5-flash
- gemini-1.5-pro

**Cohere**
- command-r
- command-r-plus

## Project Structure

```
ai-council/
├── index.html              # Frontend (single file)
├── requirements.txt        # Python dependencies
├── README.md
├── .env                    # API keys (gitignored)
│
└── backend/
    ├── __init__.py
    ├── main.py             # FastAPI app entry point
    ├── config.py           # Settings and provider config
    │
    ├── models/
    │   ├── __init__.py
    │   ├── requests.py     # API request models
    │   ├── responses.py    # API response models
    │   ├── session.py      # Session state management
    │   └── llm_contracts.py # LLM response schemas
    │
    ├── pipeline/
    │   ├── __init__.py
    │   ├── engine.py       # Main orchestration logic
    │   ├── orchestrator.py # Expert creation
    │   ├── expert.py       # Expert response generation
    │   ├── judge.py        # Verdict generation
    │   └── prompt_builder.py # System prompts
    │
    └── llm/
        ├── __init__.py
        ├── gateway.py      # Unified LLM interface
        └── groq_provider.py # Provider implementations
```

## Development

### Run in Development Mode

```bash
# Backend with auto-reload
uvicorn backend.main:app --reload --port 8000

# Frontend - just refresh browser after changes
```

### Add New LLM Provider

1. Create `backend/llm/new_provider.py`:

```python
from backend.llm.gateway import LLMProvider

class NewProvider(LLMProvider):
    async def generate(self, prompt: str, system: str) -> str:
        # Implement API call
        pass
```

2. Register in `backend/llm/gateway.py`

3. Add to `AVAILABLE_PROVIDERS` in `backend/config.py`

### Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Use Cases

- **Technical Decisions**: "Should we use Kubernetes or Docker Swarm?"
- **Architecture Reviews**: "Monolith vs microservices for this use case?"
- **Research Synthesis**: "What are the tradeoffs of transformer architectures?"
- **Product Strategy**: "What features should we prioritize for MVP?"
- **Learning**: "Explain the differences between React and Vue's reactivity systems"
- **Writing Assistance**: "Help me refine this argument with counterpoints"

## How It Works: The Science

AI Council is based on research showing that:

1. **Dialectical Reasoning**: Forcing models to consider opposing viewpoints improves reasoning quality (Wei et al., 2022)

2. **Multi-Agent Debate**: Having multiple LLM instances debate produces more accurate answers than single responses (Du et al., 2023)

3. **Perspective Diversity**: Different "personas" cause models to generate more varied and comprehensive analyses (Shanahan et al., 2023)

4. **Iterative Refinement**: Multiple rounds of critique and revision lead to stronger arguments (Madaan et al., 2023)

## Limitations

- Requires API keys (costs money except for Groq free tier)
- Debate quality depends on underlying model capabilities
- Can be slow for many experts/rounds
- May produce inconsistent results with smaller models
- Not suitable for factual questions with single correct answers

## Roadmap

- [ ] Streaming responses within each expert
- [ ] Human-in-the-loop: allow user to inject comments
- [ ] Memory: save and reference previous council sessions
- [ ] Custom expert definitions
- [ ] Voice interface
- [ ] Multi-language support
- [ ] Self-hosted model support (Ollama, vLLM)

## License

MIT License - see [LICENSE](LICENSE) file.

## Acknowledgments

- Inspired by multi-agent debate research from DeepMind, Microsoft Research, and others
- Built with FastAPI, modern JavaScript, and ❤️

## Citation

If you use AI Council in your research, please cite:

```bibtex
@software{ai_council_2024,
  title = {AI Council: Multi-Agent Debate System},
  author = {Your Name},
  year = {2024},
  url = {https://github.com/yourusername/ai-council}
}
```
# llm_consilium
