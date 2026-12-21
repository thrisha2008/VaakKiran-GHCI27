"""VaakKiran - a consent-first classroom voice bridge.

Run locally:
    python -m streamlit run app.py

Set GEMINI_API_KEY in .streamlit/secrets.toml or Streamlit Community Cloud secrets.
"""

import asyncio
import html
import io
from concurrent.futures import ThreadPoolExecutor

import edge_tts
import streamlit as st
from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel, Field


st.set_page_config(
    page_title="VaakKiran | Classroom Voice Bridge",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Keep this overrideable: model availability can vary by account and region.
DEFAULT_MODEL = "gemini-2.5-flash"

LANGUAGES = {
    "English": {
        "instruction": "Write in clear, simple English.",
        "voice": "en-IN-NeerjaNeural",
        "sample": "Could you please repeat the question?",
    },
    "Kannada + English": {
        "instruction": (
            "Mix simple Kannada and English naturally. Write Kannada words in Kannada script "
            "and keep technical terms in English."
        ),
        "voice": "kn-IN-SapnaNeural",
        "sample": "ದಯವಿಟ್ಟು question ಇನ್ನೊಮ್ಮೆ ಹೇಳಿ.",
    },
    "Hindi + English": {
        "instruction": (
            "Mix simple Hindi and English naturally. Write Hindi words in Devanagari "
            "and keep technical terms in English."
        ),
        "voice": "hi-IN-SwaraNeural",
        "sample": "कृपया question एक बार फिर बोलिए।",
    },
}

QUICK_PHRASES = {
    "I have a doubt": (
        "I have a doubt.",
        "ನನಗೆ ಒಂದು doubt ಇದೆ.",
        "मेरा एक doubt है।",
    ),
    "Please repeat": (
        "Could you please repeat the question?",
        "ದಯವಿಟ್ಟು question ಇನ್ನೊಮ್ಮೆ ಹೇಳಿ.",
        "कृपया question एक बार फिर बोलिए।",
    ),
    "Give me a moment": (
        "Please give me a moment to think.",
        "ನನಗೆ ಯೋಚಿಸಲು ಸ್ವಲ್ಪ time ಕೊಡಿ.",
        "मुझे सोचने के लिए थोड़ा समय दीजिए।",
    ),
    "I want to answer": (
        "I want to answer.",
        "ನಾನು answer ಹೇಳಬೇಕು.",
        "मैं answer देना चाहता/चाहती हूँ।",
    ),
}

DEMO_TERMS = ["current", "voltage", "resistance", "Ohm's Law", "circuit"]
DEMO_OPTIONS = [
    "Can you please repeat the question?",
    "I think current is the flow of charge.",
    "I have a doubt about resistance.",
]
DEMO_SPRINT = [
    {
        "kind": "Notice",
        "title": "Spot the relationship",
        "prompt": "In Ohm's Law, what happens to current if voltage increases while resistance stays the same?",
        "hint": "Think: I = V / R.",
        "model_insight": "Current increases when voltage increases and resistance is unchanged.",
    },
    {
        "kind": "Explain",
        "title": "Say it in your own words",
        "prompt": "Explain resistance to a younger student in one or two simple sentences.",
        "hint": "Use the idea of something slowing a flow.",
        "model_insight": "Resistance is how much a material opposes the flow of electric current.",
    },
    {
        "kind": "Apply",
        "title": "Try a tiny problem",
        "prompt": "A circuit has 6 V and 2 ohms of resistance. What is the current?",
        "hint": "Use I = V / R.",
        "model_insight": "I = 6 / 2, so the current is 3 A.",
    },
]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Noto+Sans+Devanagari:wght@400;700&family=Noto+Sans+Kannada:wght@400;700&display=swap');

:root { --forest: #123F39; --leaf: #247A5C; --mist: #ECF5F0; --ink: #182423; --warm: #F5B942; --line: #C9D8D1; }
.stApp, .stApp * { font-family: 'Atkinson Hyperlegible', 'Noto Sans Kannada', 'Noto Sans Devanagari', sans-serif; }
[data-testid="stHeader"] { background: rgba(0,0,0,0); }
.block-container { max-width: 1240px; padding-top: 1.3rem; padding-bottom: 2.5rem; }
.brand { background: var(--forest); border-radius: 18px; padding: 1.35rem 1.5rem; color: white; margin-bottom: 1rem; }
.brand h1 { color: white; font-size: 2rem; margin: 0; letter-spacing: -0.03em; }
.brand p { color: #D9EEE4; margin: .25rem 0 0; font-size: 1.03rem; }
.eyebrow { color: var(--leaf); font-size: .78rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; margin-bottom: .35rem; }
.status { background: var(--mist); border: 1px solid var(--line); border-radius: 12px; color: var(--forest); padding: .65rem .85rem; margin: .35rem 0 1rem; font-weight: 700; }
.step { background: white; border: 1px solid var(--line); border-radius: 14px; padding: .95rem 1rem; min-height: 104px; }
.step b { color: var(--forest); font-size: 1.05rem; }
.step p { color: #51615D; font-size: .9rem; margin: .35rem 0 0; }
.consent { background: #FFF8E6; border-left: 4px solid var(--warm); border-radius: 8px; color: #553D08; padding: .7rem .85rem; margin: .75rem 0; }
.small-note { color: #5A6965; font-size: .88rem; }
.suggestion { background: #F6FAF8; border: 1px solid var(--line); border-radius: 12px; padding: .8rem .9rem; margin: .4rem 0; }
.feed-card { background: linear-gradient(135deg, #123F39 0%, #1E6654 100%); border-radius: 20px; color: white; padding: 1.55rem; margin: .55rem 0 1rem; min-height: 255px; }
.feed-card .kicker { color: #D7F2E6; font-size: .78rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; }
.feed-card h2 { color: white; font-size: 1.75rem; line-height: 1.12; margin: .5rem 0 .7rem; }
.feed-card p { color: #EEF9F3; font-size: 1.03rem; line-height: 1.5; }
.micro-win { background: #E8F5EE; border: 1px solid var(--line); color: #123F39; border-radius: 12px; padding: .75rem .9rem; margin-top: .65rem; }
.stop-card { background: #FFF8E6; border: 1px solid #E8D39A; color: #553D08; border-radius: 16px; padding: 1rem; margin-top: 1rem; }
.stButton > button { border-radius: 10px; font-weight: 700; min-height: 2.8rem; }
.stButton > button[kind="primary"] { background: var(--forest); border-color: var(--forest); }
.stButton > button[kind="primary"]:hover { background: #0D302B; border-color: #0D302B; }
div[data-testid="stAudioInput"] { border: 1px solid var(--line); border-radius: 12px; padding: .5rem; }
</style>
"""


class LessonContext(BaseModel):
    terms: list[str] = Field(description="Five to eight key school-level terms, formulas or concepts.")


class Interpretations(BaseModel):
    options: list[str] = Field(description="Up to three short possible messages the student may mean.")


class Feedback(BaseModel):
    what_worked: str
    next_step: str
    sample_answer: str


class SprintCard(BaseModel):
    kind: str = Field(description="One of: Notice, Explain, Apply")
    title: str
    prompt: str
    hint: str
    model_insight: str


class SprintPack(BaseModel):
    cards: list[SprintCard]


def secret(name: str, default: str = "") -> str:
    """Read a secret safely; Streamlit raises when no secrets file exists locally."""
    try:
        return st.secrets.get(name, default)
    except (FileNotFoundError, AttributeError):
        return default


@st.cache_resource(show_spinner=False)
def gemini_client(api_key: str):
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=60_000))


def ask_gemini(parts, schema=None):
    """Make one focused model request. The caller decides when AI is used."""
    api_key = secret("GEMINI_API_KEY")
    if not api_key:
        st.error("This app needs a Gemini API key in Streamlit secrets before AI features can run.")
        return None

    config = None
    if schema:
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0.2,
        )
    try:
        response = gemini_client(api_key).models.generate_content(
            model=secret("GEMINI_MODEL", DEFAULT_MODEL),
            contents=parts,
            config=config,
        )
        result = response.parsed if schema else response.text
        if not result:
            st.warning("No useful response came back. Try again or use the quick phrases.")
        return result
    except Exception:
        st.error("I could not connect to the AI right now. Check the key or internet and try again.")
        return None


async def _tts(text: str, voice: str, rate: str) -> bytes:
    chunks = []
    async for chunk in edge_tts.Communicate(text, voice, rate=rate).stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


@st.cache_data(show_spinner=False, max_entries=80)
def make_audio(text: str, voice: str, rate: str) -> bytes:
    with ThreadPoolExecutor(max_workers=1) as pool:
        audio = pool.submit(asyncio.run, _tts(text, voice, rate)).result(timeout=35)
    if not audio:
        raise RuntimeError("No audio was returned")
    return audio


def audio_part(recording):
    # Streamlit normally records WAV. Preserve the browser-provided MIME type when available.
    return types.Part.from_bytes(
        data=recording.getvalue(), mime_type=getattr(recording, "type", None) or "audio/wav"
    )


def pill_list(items: list[str]):
    if items:
        st.caption("  •  ".join(items))


def clear_bridge():
    for key in ("options", "draft", "audio_ready", "spoken_preview"):
        st.session_state.pop(key, None)


def set_draft(text: str):
    st.session_state.draft = text
    st.session_state.pop("spoken_preview", None)


def init_state():
    defaults = {
        "language": "English",
        "topic": "",
        "terms": [],
        "loaded_topic": "",
        "draft": "",
        "speed": 0,
        "history": [],
        "practice_round": 0,
        "sprint_pack": [],
        "sprint_index": 0,
        "sprint_answers": {},
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def load_lesson(topic, photo):
    if not topic.strip() and not photo:
        st.warning("Add a lesson topic or a photo first.")
        return

    parts = [
        "Extract 5 to 8 key terms, formulas and concepts from this school lesson. "
        "Use short terms suitable for a teacher to recognize. Do not add an explanation. "
        f"Topic: {topic.strip() or 'Read the attached image'}"
    ]
    if photo:
        image = Image.open(io.BytesIO(photo.getvalue()))
        image.thumbnail((1600, 1600))
        parts.append(image)

    with st.spinner("Reading the lesson context..."):
        lesson = ask_gemini(parts, LessonContext)
    if lesson and lesson.terms:
        st.session_state.terms = [term.strip() for term in lesson.terms[:8] if term.strip()]
        st.session_state.loaded_topic = topic.strip() or "Lesson from photo"
        clear_bridge()
        st.session_state.pop("practice_question", None)
        st.session_state.pop("practice_feedback", None)


def load_demo_lesson():
    st.session_state.topic = "Electricity - Ohm's Law"
    st.session_state.loaded_topic = "Electricity - Ohm's Law"
    st.session_state.terms = DEMO_TERMS
    clear_bridge()
    st.toast("Demo lesson loaded")


def start_demo_sprint():
    st.session_state.sprint_pack = DEMO_SPRINT
    st.session_state.sprint_index = 0
    st.session_state.sprint_answers = {}


def start_ai_sprint():
    """Create a deliberately finite learning feed: three cards, then a stopping point."""
    if not st.session_state.terms:
        st.info("Load a lesson context first, or use the Electricity demo lesson.")
        return
    instruction = LANGUAGES[st.session_state.language]["instruction"]
    prompt = (
        f"Create exactly 3 tiny study cards from this school lesson: {', '.join(st.session_state.terms)}. {instruction} "
        "The cards must be in this order: Notice, Explain, Apply. Each card needs a short title, one clear prompt, "
        "one short hint, and a 1-2 sentence model insight. Use only the supplied lesson ideas. Do not use points, streaks, "
        "leaderboards, guilt, urgency, or any language designed to keep a learner studying longer."
    )
    with st.spinner("Building a short study sprint..."):
        pack = ask_gemini(prompt, SprintPack)
    if pack and pack.cards:
        st.session_state.sprint_pack = [card.model_dump() for card in pack.cards[:3]]
        st.session_state.sprint_index = 0
        st.session_state.sprint_answers = {}


def get_voice():
    return LANGUAGES[st.session_state.language]["voice"]


def speak_preview(text: str):
    if not text.strip():
        st.warning("Choose or type a message first.")
        return
    st.session_state.spoken_preview = text.strip()
    if text.strip() not in st.session_state.history:
        st.session_state.history.insert(0, text.strip())
        st.session_state.history = st.session_state.history[:4]


def render_audio_player():
    text = st.session_state.get("spoken_preview", "")
    if not text:
        return
    st.markdown("<div class='suggestion'><b>Ready to play</b><br>" + html.escape(text) + "</div>", unsafe_allow_html=True)
    try:
        rate = f"{st.session_state.speed:+d}%"
        st.audio(make_audio(text, get_voice(), rate), format="audio/mp3")
        st.caption("The student controls when the message is played.")
    except Exception:
        st.warning("Voice could not load. The message is still available as readable text.")


def bridge_view():
    st.markdown("<div class='eyebrow'>Classroom bridge</div>", unsafe_allow_html=True)
    st.subheader("Turn a student's intended message into something they choose to share")
    st.markdown(
        "<div class='consent'><b>Student stays in control.</b> The app suggests possible meanings; it never speaks a sentence until the student chooses or edits it. Audio is used only for this request and is not saved by the app.</div>",
        unsafe_allow_html=True,
    )

    setup, capture, confirm = st.columns([1.0, 1.15, 1.25], gap="large")

    with setup:
        st.markdown("<div class='step'><b>Before class</b><p>Set the lesson context so suggestions use the right words.</p></div>", unsafe_allow_html=True)
        st.selectbox("Response language", list(LANGUAGES), key="language", on_change=clear_bridge)
        with st.form("lesson_form", clear_on_submit=False):
            topic = st.text_input("Lesson topic", key="topic", placeholder="e.g. Ohm's Law")
            photo = st.file_uploader("Optional: textbook or board photo", type=["jpg", "jpeg", "png"])
            load = st.form_submit_button("Load lesson context", type="primary", use_container_width=True)
        if load:
            load_lesson(topic, photo)
        st.button("Use Electricity demo lesson", on_click=load_demo_lesson, use_container_width=True)
        if st.session_state.terms:
            st.success(f"Context loaded: {st.session_state.loaded_topic}")
            pill_list(st.session_state.terms)
        else:
            st.caption("No lesson context yet. Quick phrases still work.")
        st.slider("Voice speed", -20, 20, step=10, key="speed", help="Change the playback speed, not the student's message.")

    with capture:
        st.markdown("<div class='step'><b>1. Share your idea</b><p>Record a short message, or use a quick phrase when speaking feels hard.</p></div>", unsafe_allow_html=True)
        recording = st.audio_input("Record your message")
        if st.button("Suggest what I might mean", type="primary", disabled=recording is None, use_container_width=True):
            context = ", ".join(st.session_state.terms) or "No lesson context has been loaded."
            instruction = LANGUAGES[st.session_state.language]["instruction"]
            prompt = (
                "A student wants to contribute in class. The recording may be unclear because a classroom is noisy or speech may be hard to understand. "
                f"Lesson context: {context}. {instruction} "
                "Return up to 3 short, distinct possible messages. They must be plausible from the audio and lesson context. "
                "Do not diagnose the student, judge their speech, invent personal details, answer the lesson question, or claim certainty. "
                "The student will choose or edit the final wording. If no speech is audible, return an empty list."
            )
            with st.spinner("Finding a few possible meanings..."):
                result = ask_gemini([prompt, audio_part(recording)], Interpretations)
            if result and result.options:
                st.session_state.options = [item.strip() for item in result.options[:3] if item.strip()]
                if st.session_state.options:
                    set_draft(st.session_state.options[0])
            elif result:
                st.info("I could not find clear words in that recording. Try again, type your message, or use a quick phrase.")

        st.markdown("<p class='small-note'><b>Or choose a quick phrase</b></p>", unsafe_allow_html=True)
        language_index = list(LANGUAGES).index(st.session_state.language)
        quick_columns = st.columns(2)
        for number, (label, translations) in enumerate(QUICK_PHRASES.items()):
            if quick_columns[number % 2].button(label, key=f"quick_{number}", use_container_width=True):
                set_draft(translations[language_index])

        if st.button("Show a transparent demo example", use_container_width=True):
            st.session_state.options = DEMO_OPTIONS
            set_draft(DEMO_OPTIONS[0])
            st.caption("Demo example only - no audio was analysed.")

    with confirm:
        st.markdown("<div class='step'><b>2. Choose, edit, then play</b><p>The suggested wording is never final. The student decides.</p></div>", unsafe_allow_html=True)
        options = st.session_state.get("options", [])
        if options:
            selected = st.radio("Possible meanings", options, index=0, key="selected_meaning")
            if st.button("Use this wording", use_container_width=True):
                set_draft(selected)
        else:
            st.info("Possible meanings will appear here after a recording. You can always type directly below.")

        draft = st.text_area("Final message", value=st.session_state.get("draft", ""), height=120, placeholder=LANGUAGES[st.session_state.language]["sample"])
        # Keep the text area deliberately outside automatic AI flows: edits are the student's words.
        st.session_state.draft = draft
        if st.button("Prepare audio", type="primary", use_container_width=True):
            speak_preview(draft)
        render_audio_player()

        if st.session_state.history:
            with st.expander("Recent chosen messages"):
                for index, old_message in enumerate(st.session_state.history):
                    if st.button(old_message, key=f"history_{index}", use_container_width=True):
                        set_draft(old_message)


def practice_view():
    st.markdown("<div class='eyebrow'>Private practice</div>", unsafe_allow_html=True)
    st.subheader("Practise a short answer before raising your hand")
    st.caption("Feedback is about the science content, never accent, fluency, or speech pattern.")

    if not st.session_state.terms:
        st.info("Load a lesson context in Classroom bridge first, or use the Electricity demo lesson.")
        st.button("Use Electricity demo lesson", on_click=load_demo_lesson)
        return

    examiner, coach = st.columns([1, 1], gap="large")
    context = ", ".join(st.session_state.terms)
    instruction = LANGUAGES[st.session_state.language]["instruction"]

    with examiner:
        st.markdown("<div class='step'><b>Question</b><p>One short question. No trick questions.</p></div>", unsafe_allow_html=True)
        if st.button("Ask me a practice question", type="primary", use_container_width=True):
            prompt = (
                f"Lesson context: {context}. {instruction} Ask exactly one short school-level viva question. "
                "Use familiar words. Return only the question."
            )
            with st.spinner("Preparing a question..."):
                question = ask_gemini(prompt)
            if question:
                st.session_state.practice_question = question.strip()
                st.session_state.practice_round += 1
                st.session_state.pop("practice_feedback", None)

        if question := st.session_state.get("practice_question"):
            st.markdown("<div class='suggestion'><b>Try this:</b><br>" + html.escape(question) + "</div>", unsafe_allow_html=True)
            if st.button("Prepare spoken question", use_container_width=True):
                speak_preview(question)
                render_audio_player()

    with coach:
        st.markdown("<div class='step'><b>Your answer</b><p>Type or record. You can retry as many times as you want.</p></div>", unsafe_allow_html=True)
        question = st.session_state.get("practice_question")
        if not question:
            st.info("Generate a question to begin.")
            return
        typed = st.text_area("Type your answer", key=f"practice_text_{st.session_state.practice_round}", height=105)
        spoken = st.audio_input("Or record your answer", key=f"practice_audio_{st.session_state.practice_round}")
        if st.button("Check the science, kindly", type="primary", use_container_width=True):
            if not typed.strip() and not spoken:
                st.warning("Type or record an answer first.")
            else:
                prompt = (
                    f"Question: {question}. Lesson context: {context}. {instruction} "
                    "Be a kind science teacher. Assess only factual understanding, never speech, accent, grammar, or confidence. "
                    "what_worked: one specific thing the student understood. "
                    "next_step: one small correction or missing idea. "
                    "sample_answer: a short accurate answer."
                )
                answer_part = f"Typed answer: {typed}" if typed.strip() else audio_part(spoken)
                with st.spinner("Checking the science..."):
                    st.session_state.practice_feedback = ask_gemini([prompt, answer_part], Feedback)

        feedback = st.session_state.get("practice_feedback")
        if feedback:
            st.success("**What worked**\n\n" + feedback.what_worked)
            st.info("**One next step**\n\n" + feedback.next_step)
            st.markdown("<div class='suggestion'><b>A clear sample answer</b><br>" + html.escape(feedback.sample_answer) + "</div>", unsafe_allow_html=True)


def sprint_view():
    """A finite, card-first study experience inspired by feeds, not infinite scrolling."""
    st.markdown("<div class='eyebrow'>Study sprint</div>", unsafe_allow_html=True)
    st.subheader("Three small cards. One clear stopping point.")
    st.markdown(
        "<div class='consent'><b>Designed to be engaging, not endless.</b> There are only three cards in a sprint. "
        "When you finish, the app invites you to pause, not to keep scrolling.</div>",
        unsafe_allow_html=True,
    )

    controls, context = st.columns([1.1, 1], gap="large")
    with controls:
        st.button("Start Electricity demo sprint", on_click=start_demo_sprint, type="primary", use_container_width=True)
        st.button("Build a 3-card sprint from my lesson", on_click=start_ai_sprint, use_container_width=True)
    with context:
        topic = st.session_state.loaded_topic or "Electricity demo is ready to use"
        st.markdown(f"<div class='status'>Current topic: {html.escape(topic)}</div>", unsafe_allow_html=True)

    pack = st.session_state.sprint_pack
    if not pack:
        st.markdown("<div class='micro-win'><b>How it works</b><br>Each sprint has one Notice card, one Explain card, and one Apply card. Your answer is private to this browser session.</div>", unsafe_allow_html=True)
        return

    current = st.session_state.sprint_index
    total = len(pack)
    if current >= total:
        st.progress(1.0, text="Sprint complete - 3 of 3 cards explored")
        st.markdown("<div class='stop-card'><b>Nice work. Stop while the idea is fresh.</b><br>Take a short break, write one question for your teacher, or come back later with a new lesson. There is no streak to protect.</div>", unsafe_allow_html=True)
        if st.button("Start a fresh 3-card sprint", use_container_width=True):
            start_ai_sprint() if st.session_state.terms else start_demo_sprint()
        return

    card = pack[current]
    st.progress(current / total, text=f"Card {current + 1} of {total}")
    st.markdown(
        "<div class='feed-card'>"
        f"<div class='kicker'>{html.escape(card['kind'])} card</div>"
        f"<h2>{html.escape(card['title'])}</h2>"
        f"<p>{html.escape(card['prompt'])}</p>"
        "</div>",
        unsafe_allow_html=True,
    )
    answer_key = f"sprint_answer_{current}"
    answer = st.text_area("Your thought", key=answer_key, height=100, placeholder="A rough answer is enough - this is practice, not a test.")
    with st.expander("Need a small clue?"):
        st.write(card["hint"])
    with st.expander("Compare with a helpful answer"):
        st.write(card["model_insight"])

    first, second = st.columns(2)
    with first:
        if st.button("Save this thought", use_container_width=True):
            st.session_state.sprint_answers[current] = answer
            st.toast("Saved in this session")
    with second:
        if st.button("Next card", type="primary", use_container_width=True):
            st.session_state.sprint_answers[current] = answer
            st.session_state.sprint_index += 1
            st.rerun()

    if st.button("End this sprint here", use_container_width=True):
        st.session_state.sprint_pack = []
        st.session_state.sprint_index = 0
        st.rerun()


init_state()
st.markdown(CSS, unsafe_allow_html=True)
st.markdown("""
<div class="brand">
  <h1>VaakKiran</h1>
  <p>Make your answer heard - with context, choice, and dignity.</p>
</div>
""", unsafe_allow_html=True)

header_left, header_right = st.columns([1.45, 1])
with header_left:
    lesson_label = st.session_state.loaded_topic or "No lesson context loaded"
    st.markdown(f"<div class='status'>Language: {html.escape(st.session_state.language)} &nbsp; | &nbsp; Lesson: {html.escape(lesson_label)}</div>", unsafe_allow_html=True)
with header_right:
    mode = st.radio("Choose a workspace", ["Classroom bridge", "Study sprint", "Private practice"], horizontal=True, label_visibility="collapsed")

if mode == "Classroom bridge":
    bridge_view()
elif mode == "Study sprint":
    sprint_view()
else:
    practice_view()

st.divider()
st.caption("VaakKiran is a communication aid, not a voice diagnosis tool. It offers choices; the student owns the final message.")
