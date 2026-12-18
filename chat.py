import base64
import difflib
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from app.engines.chain import add_block, verify_chain
from app.engines.claims import agreement, render_claims
from app.engines.harm import check_harm
from app.engines.injection import check_injection
from app.engines.privacy import protect_privacy, redact_privacy, restore_privacy
from app.engines.review import add_item
from app.engines.trust import check_trust

MODEL = "gemma3:1b"   # understands many languages
URL = "http://localhost:11434/api/chat"   # Ollama runs on your own laptop
SPLIT = "\n\x00\n"
DOTS = ":material/more_horiz:"   # three dots instead of person and robot
SYSTEM = ("You are TrustLayer AI. The user may write in any language, in Hinglish, or with "
          "spelling mistakes. First understand the meaning. Then ALWAYS reply in the same "
          "language and script the user used, in simple words. Give detailed answers: start with a "
          "short direct answer, then explain with headings, bullet points and a simple example.")

PICTURE_WORDS = ["picture", "photo", "image", "pic", "tasveer", "tasvir", "फोटो", "तस्वीर", "चित्र"]
DIAGRAM_WORDS = ["diagram", "flowchart", "chart", "डायग्राम", "आरेख"]
FILLERS = {"show", "me", "a", "an", "the", "of", "please", "plz", "draw", "make", "give",
           "dikhao", "dikha", "banao", "bana", "do", "de", "ka", "ki", "ke", "mujhe",
           "दिखाओ", "बनाओ", "का", "की", "के", "मुझे"}


def ask_ai(messages, model=MODEL, options=None):
    body = json.dumps({"model": model, "messages": messages, "stream": False,
                       "options": options or {}}).encode()
    request = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)["message"]["content"]


def stream_ai(messages, model):
    """Give the answer piece by piece, like ChatGPT typing."""
    body = json.dumps({"model": model, "messages": messages, "stream": True}).encode()
    request = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        for line in response:
            yield json.loads(line).get("message", {}).get("content", "")


def suggest_next(safe_question, safe_answer, model):
    """Ask the AI for 3 short follow-up questions, like ChatGPT."""
    prompt = ("Write 3 short follow-up questions the user may want to ask next. "
              "Use the same language as the user. One question per line. No numbers, no other text.\n"
              f"User question: {safe_question[:500]}\nAnswer: {safe_answer[:1500]}")
    try:
        lines = ask_ai([{"role": "user", "content": prompt}], model).splitlines()
    except (OSError, ValueError):
        return []
    clean = [re.sub(r"^[\s\d.)*#-]+", "", x).replace("*", "").strip() for x in lines]
    return [x for x in clean if 3 < len(x) < 90][:3]


def installed_models():
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=5) as response:
            return [m["name"] for m in json.load(response)["models"]] or [MODEL]
    except OSError:
        return [MODEL]


def show(text):
    # Markdown gives headings, lists and code boxes. Images are turned into links
    # so an answer cannot make the browser load an outside address by itself.
    st.markdown(text.replace("![", "["))


def find_command(text):
    """Return ('picture' / 'diagram' / None, topic). Small spelling mistakes are fine."""
    words = [w.strip("/\\.,?!:") for w in text.split()]
    words = [w for w in words if w]
    while words and words[0].lower() in FILLERS:
        words.pop(0)
    while words and words[-1].lower() in FILLERS:
        words.pop()
    for position in (0, -1):
        if not words:
            break
        word = words[position].lower()
        for kind, known in (("picture", PICTURE_WORDS), ("diagram", DIAGRAM_WORDS)):
            if word in known or (len(word) > 4 and difflib.get_close_matches(word, known, 1, 0.8)):
                words.pop(position)
                while words and words[0].lower() in FILLERS:
                    words.pop(0)
                while words and words[-1].lower() in FILLERS:
                    words.pop()
                return kind, " ".join(words)
    return None, ""


def fix_topic(topic):
    """Ask the AI for the correct English name."""
    prompt = ("Correct the spelling and translate into English. "
              f"Reply with only the name, nothing else: {topic}")
    lines = ask_ai([{"role": "user", "content": prompt}]).strip().splitlines()
    return lines[0].strip(" .\"'*")[:80] if lines else topic


def find_picture(topic):
    query = urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": topic, "gsrlimit": 5, "gsrenablerewrites": 1,
        "prop": "pageimages|info", "inprop": "url", "pithumbsize": 600,
    })
    request = urllib.request.Request("https://en.wikipedia.org/w/api.php?" + query,
                                     headers={"User-Agent": "TrustLayerStudentProject/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        pages = json.load(response).get("query", {}).get("pages", {})
    for page in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        if "thumbnail" in page:
            return page
    return None


st.set_page_config(page_title="TrustLayer AI", page_icon="🛡️", layout="centered")

LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
    '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0" stop-color="#22d3ee"/><stop offset="1" stop-color="#7c3aed"/>'
    '</linearGradient></defs>'
    '<path d="M60 6 108 24v34c0 28-20 47-48 56C32 105 12 86 12 58V24Z" fill="url(#g)"/>'
    '<path d="M60 18 97 32v26c0 21-15 36-37 44-22-8-37-23-37-44V32Z" fill="#0b1424"/>'
    '<g stroke="#67e8f9" stroke-width="3" fill="none">'
    '<path d="M60 40V28M44 56H32M76 56h12M60 72v14"/></g>'
    '<g fill="#67e8f9"><circle cx="60" cy="28" r="4"/><circle cx="32" cy="56" r="4"/>'
    '<circle cx="88" cy="56" r="4"/><circle cx="60" cy="86" r="4"/></g>'
    '<circle cx="60" cy="56" r="17" fill="url(#g)"/>'
    '<path d="m52 56 6 6 11-12" stroke="#fff" stroke-width="5" fill="none" '
    'stroke-linecap="round" stroke-linejoin="round"/></svg>'
)
LOGO_URL = "data:image/svg+xml;base64," + base64.b64encode(LOGO_SVG.encode()).decode()

st.markdown(
    "<style>"
    ".hero{display:flex;align-items:center;justify-content:center;gap:16px;margin-bottom:4px}"
    ".hero img{width:72px}"
    ".brand{font-size:40px;font-weight:800;line-height:1.1;"
    "background:linear-gradient(90deg,#22d3ee,#a78bfa);-webkit-background-clip:text;"
    "background-clip:text;color:transparent}"
    ".tag{font-size:14px;opacity:.75;letter-spacing:1px}"
    ".grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:22px 0}"
    ".card{border:1px solid rgba(125,211,252,.25);border-radius:14px;padding:14px;"
    "background:linear-gradient(145deg,rgba(34,211,238,.08),rgba(124,58,237,.10))}"
    ".card b{display:block;margin:6px 0 2px}.card span{font-size:13px;opacity:.75}"
    ".icon{font-size:26px}"
    "[data-testid=stChatInput]{border:2px solid transparent;border-radius:26px;"
    "background:linear-gradient(#161b26,#161b26) padding-box,"
    "linear-gradient(90deg,#22d3ee,#7c3aed) border-box;"
    "box-shadow:0 0 18px rgba(34,211,238,.25)}"
    "[data-testid=stChatInput] textarea{font-size:17px}"
    "[data-testid=stChatMessage]{border-radius:16px;padding:12px 16px;margin-bottom:8px}"
    "@keyframes blink{50%{opacity:0}}"
    ".cursor{color:#22d3ee;animation:blink 1s infinite}"
    "</style>"
    f'<div class="hero"><img src="{LOGO_URL}" alt="TrustLayer logo"><div>'
    '<div class="brand">TrustLayer AI</div>'
    '<div class="tag">SAFE • PRIVATE • TRUSTED</div></div></div>',
    unsafe_allow_html=True,
)

FEATURES = [
    ("🔒", "Privacy Shield", "Hides email, phone and passwords from AI"),
    ("🚨", "Attack Blocker", "Stops common prompt injection tricks"),
    ("⭐", "Trust Score", "Shows warning signs in every answer"),
    ("🖼️", "Photos", "Try: taj mahal photo"),
    ("📊", "Diagrams", "Try: diagram how to make tea"),
    ("📜", "Audit History", "Saves every answer check"),
]


def use_suggestion(text):
    st.session_state["pending"] = text


st.session_state.setdefault("chats", [[]])
st.session_state.setdefault("current", 0)

with st.sidebar:
    if st.button("➕ New Chat"):
        st.session_state["chats"].append([])
        st.session_state["current"] = len(st.session_state["chats"]) - 1
    for number, old_chat in enumerate(st.session_state["chats"]):
        title = old_chat[0]["content"][:25] if old_chat else "New chat"
        if st.button(title, key=f"chat_{number}"):
            st.session_state["current"] = number
    st.success("🛡️ Protection is ON")
    if st.button("🔗 Verify audit chain"):
        ok, count, broken = verify_chain()
        if ok:
            st.success(f"Chain is intact ({count} records).")
        else:
            st.error(f"Record #{broken} was changed. The history is not trustworthy.")
    models = installed_models()
    model = st.selectbox("AI model", models, index=models.index(MODEL) if MODEL in models else 0)
    hidden = st.text_input("Names or words to hide (comma separated):", type="password").split(",")

history_now = st.session_state["chats"][st.session_state["current"]]

for position, msg in enumerate(history_now):
    with st.chat_message(msg["role"], avatar=DOTS):
        show(msg["content"])
        if "note" in msg:
            st.caption(msg["note"])
        if msg["role"] == "assistant" and "seen" in msg:
            with st.expander("🔍 Transparency report"):
                st.markdown("**1. What the AI actually saw** (your private data is hidden):")
                st.code(msg["seen"], language=None)
                st.markdown("**2. Claims to double-check** (🟥 risky wording, 🟧 numbers without a source):")
                st.markdown(render_claims(msg["content"]), unsafe_allow_html=True)
                st.caption(f"3. Receipt: {msg['receipt']} (linked to the audit chain)")
                if position == len(history_now) - 1 and st.button(
                        "🧪 Get a second opinion", key=f"second_{st.session_state['current']}_{position}"):
                    others = [m for m in models if m != model]
                    other = others[0] if others else model
                    with st.spinner("Asking a second AI..."):
                        try:
                            second = ask_ai([{"role": "user", "content": msg["seen"]}], other,
                                            {"temperature": 1.0, "num_predict": 300})
                        except OSError:
                            second = None
                    if second is None:
                        st.error("Second AI could not be reached.")
                    else:
                        score = agreement(msg["content"], second)
                        label = ("Both answers agree." if score >= 40 else
                                 "Partly different. Please verify." if score >= 20 else
                                 "Answers disagree. Please verify with a trusted source.")
                        st.info(f"Agreement: {score}% ({other}). {label}")
                        st.text(second)
        if msg.get("next") and position == len(history_now) - 1:
            st.markdown("**What would you like to ask next?**")
            for number, text in enumerate(msg["next"]):
                st.button(text, key=f"next_{st.session_state['current']}_{position}_{number}",
                          on_click=use_suggestion, args=(text,))

question = st.chat_input("Ask anything in any language...") or st.session_state.pop("pending", None)

if not history_now and not question:
    cards = "".join(
        f'<div class="card"><div class="icon">{icon}</div><b>{name}</b><span>{text}</span></div>'
        for icon, name, text in FEATURES
    )
    st.markdown(f'<div class="grid">{cards}</div>', unsafe_allow_html=True)
    st.caption("Try one of these:")
    examples = ["What is Python?", "Taj Mahal photo", "Diagram how to make tea"]
    for column, example in zip(st.columns(3), examples):
        column.button(example, on_click=use_suggestion, args=(example,), key=f"try_{example}")

if question:
    with st.chat_message("user", avatar=DOTS):
        st.text(question)

    kind, topic = find_command(question)

    if "Self-harm" in check_harm(question):
        st.warning("You are not alone. Please talk to someone you trust. "
                   "In India, call Tele-MANAS: 14416. In immediate danger, call 112.")
    elif check_harm(question) or check_injection(question)[1] == "High":
        st.error("Blocked by TrustLayer: this message looks unsafe.")
    elif kind:
        topic = redact_privacy(protect_privacy(topic, hidden)[0])
        if not topic:
            st.info("Please write a topic too. Example: taj mahal photo")
            st.stop()
        try:
            with st.spinner("Working..."):
                if kind == "picture":
                    # English words go straight to Wikipedia; the AI helps only if needed
                    name = topic
                    page = find_picture(topic) if topic.isascii() else None
                    if not page:
                        name = fix_topic(topic)
                        page = find_picture(name)
                    if page:
                        st.image(page["thumbnail"]["source"],
                                 caption=f"{page['title']} (from Wikipedia)")
                        st.write(page["fullurl"])
                    else:
                        st.info(f"No picture found for: {name}")
                else:
                    answer = ask_ai([{"role": "user", "content":
                        f"Give 5 very short steps for: {topic}. Fix spelling mistakes. "
                        "Use the same language. One step per line. No other text."}])
                    steps = [re.sub(r"^[\s\d.)*#-]+", "", line).replace("*", "").strip()
                             for line in answer.splitlines()]
                    steps = [s[:50].replace("\\", "").replace('"', "'")
                             for s in steps if s and not s.endswith(":")][:6]
                    boxes = " -> ".join(f'"{i}. {s}"' for i, s in enumerate(steps, 1))
                    st.graphviz_chart("digraph { node [shape=box]; " + boxes + " }")
        except OSError as error:
            st.error(f"Something could not connect: {error}")
    else:
        chat = history_now + [{"role": "user", "content": question}]
        # Hide private data in the whole chat before the AI sees it
        safe_all, vault = protect_privacy(SPLIT.join(m["content"] for m in chat), hidden)
        safe_chat = [{"role": "system", "content": SYSTEM}]
        safe_chat += [{"role": m["role"], "content": text}
                      for m, text in zip(chat, safe_all.split(SPLIT))]
        with st.chat_message("assistant", avatar=DOTS):
            box = st.empty()
            box.markdown('<span class="cursor">• • •</span>', unsafe_allow_html=True)
            safe_reply = ""
            try:
                for piece in stream_ai(safe_chat, model):
                    safe_reply += piece
                    with box.container():
                        show(restore_privacy(safe_reply, vault))
                        st.markdown('<span class="cursor">▌</span>', unsafe_allow_html=True)
            except OSError:
                st.error(f"AI not reachable. Open Ollama and run: ollama pull {model}")
            else:
                reply = restore_privacy(safe_reply, vault)
                score = check_trust(reply)[0]
                saved = redact_privacy(protect_privacy(safe_reply, hidden)[0])
                status = add_item(saved, score)
                receipt = add_block(saved, score)
                note = f"Trust Score: {score}/100 | {status} | Hidden from AI: {len(vault)}"
                st.caption(note)
                with st.spinner("Preparing next questions..."):
                    follow = suggest_next(safe_all.split(SPLIT)[-1], safe_reply, model)
                follow = [restore_privacy(x, vault) for x in follow]
                st.session_state["chats"][st.session_state["current"]] = chat + [
                    {"role": "assistant", "content": reply, "note": note, "next": follow,
                     "seen": safe_all.split(SPLIT)[-1], "receipt": receipt}]
                st.rerun()   # shows the follow-up questions at the end