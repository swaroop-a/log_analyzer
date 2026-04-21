# 🔍 AI Log Analyzer

A production-grade, multi-agent AI-powered log analysis system built with **LangChain**, **LangGraph**, and **Groq (LLaMA 3.3 70B)**.

---

## Architecture

```
Log Input → Split → Parse → Filter → LangGraph Pipeline → Output
                                           │
                    ┌──────────────────────┼───────────────────┐
                    ▼                      ▼                   ▼
             context_retriever       cache_check            (if miss)
                    │                      │                   │
                    │               ┌──────┘                planner
                    │               │                          │
                    │         (cache hit)                 investigator
                    │               │                          │
                    │         output_builder                analyzer
                    │                                          │
                    │                                        fixer
                    │                                          │
                    └─────────────────────────────────── validator
                                                               │
                                                       output_builder
```

## Project Structure

```
log_analyzer/
├── main.py                  # CLI entry point
├── config.py                # Global config (from .env)
├── graph.py                 # LangGraph pipeline
├── llm/
│   └── llm_client.py        # Pluggable LLM client (Groq / Mock)
├── input/
│   ├── log_input_handler.py # File + stdin loading
│   ├── log_splitter.py      # Multi-error splitting
│   └── log_watcher.py       # Live file monitoring (tail -f)
├── filters/
│   └── error_filter.py      # Error type filtering
├── parser/
│   └── log_parser.py        # Loguru-aware parser
├── intelligence/
│   └── error_classifier.py  # Decides if codebase access needed
├── context/
│   └── context_builder.py   # P0→P5 priority context retrieval
├── cache/
│   └── cache_manager.py     # SHA-256 fix cache + reuse logic
├── agents/
│   ├── planner_agent.py     # Investigation planner
│   ├── investigator_agent.py# Deep root-cause investigator
│   ├── analyzer_agent.py    # Analysis synthesizer
│   ├── fixer_agent.py       # Fix + diff generator
│   └── validator_agent.py   # AST lint + safety validator
├── safety/
│   └── safety_checker.py    # Rejects dangerous fixes
├── utils/
│   ├── ast_utils.py         # AST helpers
│   ├── file_utils.py        # File I/O helpers
│   └── logger.py            # Structured observability logger
├── sample_data/
│   ├── buggy_app.py         # Sample Python file with bugs
│   └── sample_logs.txt      # Sample log file
└── tests/
    └── test_pipeline.py     # Full test suite
```

---

## Setup

```bash
cd log_analyzer
pip install -r requirements.txt
cp .env .env.local   # add your GROQ_API_KEY
```

Edit `.env`:
```
GROQ_API_KEY=gsk_...your_key_here...
LLM_PROVIDER=groq
LLM_MODEL=llama-3.3-70b-versatile
MAX_ERRORS_PER_FILE=5
TOKEN_BUDGET=2000
```

---

## Usage

### Batch mode
```bash
python main.py --log_file sample_data/sample_logs.txt
```

### Filter by error type
```bash
python main.py --log_file sample_data/sample_logs.txt --error_type KeyError
```

### Live monitoring
```bash
python main.py --log_file /var/log/myapp.log --live
```

### Save results to JSON
```bash
python main.py --log_file sample_data/sample_logs.txt --output_json results.json
```

### Use mock LLM (no API key needed — for testing)
```bash
python main.py --log_file sample_data/sample_logs.txt --provider mock
```

---

## Testing

```bash
python -m pytest tests/test_pipeline.py -v
# or
python tests/test_pipeline.py
```

---

## Output Format

```json
{
  "error": "KeyError: 42",
  "file": "sample_data/buggy_app.py",
  "line": 15,
  "root_cause": "Direct dict access without existence check",
  "explanation": "...",
  "prevention": "...",
  "fix": "return self.db.get(user_id)",
  "diff": "- return self.db[user_id]\n+ return self.db.get(user_id)",
  "confidence": 0.92,
  "risk": "low",
  "safe": true,
  "validation_passed": true,
  "from_cache": false
}
```

---

## Context Priority System

| Level | Strategy | Lines |
|-------|----------|-------|
| P0 | Exact line | 1 |
| P1 | ±20 lines | ~40 |
| P2 | Logical block (AST) | varies |
| P3 | Enclosing function | varies |
| P4 | Enclosing class | varies |
| P5 | Full file | all |

Context expands progressively until the token budget is consumed.

---

## LLM Providers

| Provider | Class | Notes |
|----------|-------|-------|
| `groq` | `GroqClient` | LLaMA 3.3 70B via Groq API |
| `mock` | `MockClient` | Deterministic, no API needed |
