# TrustLayer AI

A safety layer for AI chat. It sits between you and an AI model, hides your private data, blocks common attacks, scores every answer, and keeps a tamper-evident record. The AI runs on your own laptop (Ollama), so nothing is sent to a cloud AI service.

> **Student project.** It uses simple rules and a small local AI model. It reduces risk. It does not remove it. See [Limits](#limits).

## Features

| Feature | What it does |
|---|---|
| Privacy Shield | Replaces emails, phone numbers, Aadhaar, PAN, card numbers, passwords, API keys and words you choose with tags like `[EMAIL_1]` before the AI sees them. Real values are put back only on your screen. |
| Prompt injection check | Blocks messages such as "ignore all previous instructions". |
| Harmful content check | Warns on threats, insults, dangerous requests and self-harm (shows Tele-MANAS 14416 and 112). |
| Trust Score | Scores each answer 0-100 and explains every point lost. |
| Human review | Answers with a low score wait for a person to approve or reject, with a written reason. |
| Audit history | Every decision is saved and can be downloaded as CSV. |
| Risk dashboard | Risk levels, review decisions and daily averages. |
| Transparency report | Shows the exact text the AI saw, and highlights claims to double-check. |
| Second opinion | Asks another model the same question and shows how much the answers overlap. |
| Tamper-proof chain | Each record is linked to the one before it. Changing an old record is detected. |
| Chat extras | Typing effect, many chats, follow-up questions, photos from Wikipedia, simple diagrams. |

## Requirements

- Python 3.10 or newer
- [Ollama](https://ollama.com/download) with a model, for example `gemma3:1b`
- Internet only for photos (Wikipedia) and first-time downloads

## Setup (Windows, PowerShell)

```
python -m venv venv
venv\Scripts\Activate.ps1
pip install streamlit pandas pytest
ollama pull gemma3:1b
```

## Run

Chat app:
```
python -m streamlit run app/chat.py
```

Dashboard (privacy scan, review queue, history, charts):
```
python -m streamlit run app/dashboard.py
```

## Tests
```
python -m pytest -v
```

## Project structure
```
app/
  chat.py          chat screen
  dashboard.py     review queue, history, charts
  engines/
    privacy.py     detect, hide and restore private data
    injection.py   prompt injection rules
    harm.py        harmful content rules
    trust.py       trust score
    review.py      human review and history (SQLite)
    chain.py       tamper-evident audit chain
    claims.py      claim highlighting and answer overlap
tests/
  test_engines.py
data/              local databases (created automatically)
```

## Privacy
- Databases are stored on your computer in `data/`.
- Saved records contain the hidden version of the text, not your real details.
- Only email, phone, Aadhaar, PAN, card, password and API key patterns are found automatically. Names and places must be typed in the sidebar box.

## Limits
- Safety rules match words and patterns, mostly in English. New attack styles can be missed, and harmless text can be blocked by mistake.
- The Trust Score checks writing style only. It does **not** check whether facts are true.
- Second opinion measures shared words, not correctness.
- The tamper-proof chain detects edits. It cannot detect a deleted database.
- A small local model is weaker than large cloud models, especially in Hindi and other languages.
- If a person pastes private text into another tool, TrustLayer cannot stop that.

## Roadmap
- Docker and PostgreSQL
- Cloud deployment
- Better multilingual safety checks
- Demo video

## License
Choose a license (for example MIT) before publishing.
