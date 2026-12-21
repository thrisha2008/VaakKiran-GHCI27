
"""VaakKiran - Context-Aware Classroom Voice Bridge.  Run: python -m streamlit run app.py"""
import asyncio
import html
import io
from concurrent.futures import ThreadPoolExecutor

import edge_tts
import streamlit as st
from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel

st.set_page_config(page_title="VaakKiran | Classroom Voice Bridge", page_icon="💙",
                   layout="wide", initial_sidebar_state="collapsed")

DEFAULT_MODEL = "gemini-3.5-flash-lite"  # override with GEMINI_MODEL in secrets
# Language mode: (writing instruction, Edge-TTS voice)
LANGUAGES = {
    "English": ("Write in simple English.", "en-IN-NeerjaNeural"),
    "Kannada-English": ("Mix Kannada and English naturally. Kannada words in Kannada script, "
                        "technical terms in English.", "kn-IN-SapnaNeural"),
    "Hindi-English": ("Mix Hindi and English naturally. Hindi words in Devanagari, "
                      "technical terms in English.", "hi-IN-SwaraNeural"),
}
# Button label -> spoken text in the same order as LANGUAGES
QUICK = {
    "I have a doubt": ("I have a doubt", "ನನಗೆ ಒಂದು doubt ಇದೆ", "मेरा एक doubt है"),
    "Please repeat": ("Please repeat the question", "ದಯವಿಟ್ಟು question repeat ಮಾಡಿ", "कृपया question repeat कीजिए"),
    "Give me a moment": ("Give me a moment", "ನನಗೆ ಸ್ವಲ್ಪ time ಕೊಡಿ", "मुझे थोड़ा time दीजिए"),
    "I know the answer": ("I know the answer", "ನನಗೆ answer ಗೊತ್ತು", "मुझे answer पता है"),
}
# Atkinson Hyperlegible was designed to keep similar letters easy to tell apart
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Noto+Sans+Devanagari:wght@400;700&family=Noto+Sans+Kannada:wght@400;700&display=swap');
html, body, .stApp, .stApp :is(p, h3, h4, button, input, textarea, label) {
    font-family: 'Atkinson Hyperlegible','Noto Sans Kannada','Noto Sans Devanagari',sans-serif;}
[data-testid="stHeader"] {display: none;}
.block-container {padding: 1.2rem 2rem 1rem; max-width: 1500px;}
.st-key-card_header {background: #14453D; border-radius: 12px; padding: 12px 20px;}
.st-key-card_header :is(h3, p, label, span) {color: #fff !important;}
[class*="st-key-card"]:not(.st-key-card_header) {background: #fff; border-color: #CBD6D2;
    border-radius: 12px; padding: 16px;}
.stButton button {min-height: 3rem; border-radius: 8px; font-weight: 700;}
/* Marigold marks the one action that makes sound in the room */
.st-key-speak_button button {background: #F2B21B; border-color: #F2B21B; color: #15211E;
    min-height: 4rem; font-size: 1.2rem;}
.st-key-speak_button button:hover {background: #DDA00F; border-color: #15211E; color: #15211E;}
.pill {display: inline-block; border: 1px solid #14453D; color: #14453D; background: #EAF2EF;
    border-radius: 6px; padding: 2px 10px; margin: 3px;}
.st-key-choice [role="radiogroup"] {width: 100%; gap: 8px;}
.st-key-choice [role="radiogroup"] label {width: 100%; border: 1px solid #CBD6D2;
    border-radius: 8px; padding: 10px 12px;}
.st-key-choice label:has(input:checked) {border: 2px solid #14453D; background: #EAF2EF;}
.big {font-size: 1.5rem; font-weight: 700; line-height: 1.5; margin-bottom: 8px;}
.st-key-card_header .pill, .st-key-card_header .pill * {color: #14453D !important;}
.st-key-choice, .st-key-choice > div, .st-key-choice [data-testid="stRadio"] {width: 100% !important;}
</style>"""
TALK, VIVA = "Speak in class", "Viva practice"


class LessonContext(BaseModel):
    terms: list[str]


class Interpretations(BaseModel):
    options: list[str]


class Feedback(BaseModel):
    encouragement: str
    improvement: str
    model_answer: str


# ---------- Backend ----------
def ask_gemini(parts, schema=None):
    """Send text, images or audio to Gemini. Returns None (and shows why) on failure."""
    try:
        key = st.session_state.get("typed_key") or st.secrets["GEMINI_API_KEY"]
        try:
            model = st.secrets.get("GEMINI_MODEL", DEFAULT_MODEL)
        except FileNotFoundError:
            model = DEFAULT_MODEL
        client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=60_000))
        config = None
        if schema:
            config = types.GenerateContentConfig(
                response_mime_type="application/json", response_schema=schema)
        reply = client.models.generate_content(model=model, contents=parts, config=config)
        result = reply.parsed if schema else reply.text
        if not result:
            st.warning("The AI returned nothing useful. Please try again.")
        return result
    except (KeyError, FileNotFoundError):
        st.error("Add your Gemini API key in the settings or .streamlit/secrets.toml.")
    except Exception as error:
        st.error("Could not reach the AI. Check your internet and API key, then retry.")
        st.caption(f"Technical detail: {error}")
    return None


async def _tts(text, voice, rate):
    audio = b""
    async for chunk in edge_tts.Communicate(text, voice, rate=rate).stream():
        if chunk["type"] == "audio":
            audio += chunk["data"]
    return audio


@st.cache_data(show_spinner=False, max_entries=100)
def make_audio(text, voice, rate):
    # A separate thread has its own event loop, so it never clashes with Streamlit's
    with ThreadPoolExecutor(max_workers=1) as pool:
        audio = pool.submit(asyncio.run, _tts(text, voice, rate)).result(timeout=30)
    if not audio:
        raise RuntimeError("No sound was returned")
    return audio


def big(text):
    """Large readable text. html.escape stops text being treated as code."""
    st.markdown(f'<div class="big">{html.escape(text)}</div>', unsafe_allow_html=True)


def speak(text, voice):
    text = text.strip()
    if not text:
        st.warning("Type or choose a message first.")
        return
    big(text)  # stays readable if sound fails
    try:
        rate = f"{st.session_state.speed:+d}%"
        sound = make_audio(text, voice, rate)
        st.session_state.plays = st.session_state.get("plays", 0) + 1
        with st.container(key=f"player{st.session_state.plays}"):
            st.audio(sound, format="audio/mp3", autoplay=True)
    except Exception as error:
        st.error("Voice failed. Show this screen to your teacher.")
        st.caption(f"Technical detail: {error}")
    history = st.session_state.setdefault("history", [])
    if (text, voice) not in history:
        history.insert(0, (text, voice))
        del history[5:]


def audio_part(recording):
    return types.Part.from_bytes(data=recording.getvalue(), mime_type="audio/wav")


def clear_suggestions():
    st.session_state.pop("options", None)
    st.session_state.pop("message", None)


def copy_choice():
    st.session_state.message = st.session_state.choice


def pills(items):
    st.markdown("".join(f'<span class="pill">{html.escape(i)}</span>' for i in items),
                unsafe_allow_html=True)


# Streamlit forgets a widget's value when it is off screen. Re-saving keeps it across views.
for name, default in {"language": "English", "topic": "", "speed": 0, "typed_key": ""}.items():
    st.session_state[name] = st.session_state.get(name, default)
for name in ("message", "choice"):
    if name in st.session_state:
        st.session_state[name] = st.session_state[name]

# ---------- Header ----------
st.markdown(CSS, unsafe_allow_html=True)
with st.container(key="card_header", border=True):
    left, middle, right = st.columns([1.05, 1.1, 1.4], vertical_alignment="center")
    left.markdown("### VaakKiran\nGiving every student a voice")
    status = middle.empty()  # filled at the end, after any new lesson loads
    mode = right.radio("View", [TALK, VIVA], horizontal=True, key="mode",
                       label_visibility="collapsed")

language = st.session_state.language
style, voice = LANGUAGES[language]

# ---------- View A: classroom communication ----------
if mode == TALK:
    hub, capture, confirm = st.columns([1.05, 1.25, 1.3], gap="medium")

    with hub, st.container(key="card_lesson", border=True):
        st.markdown("#### Today’s lesson")
        st.selectbox("Language", list(LANGUAGES), key="language", on_change=clear_suggestions)
        topic = st.text_input("Lesson topic", key="topic", placeholder="e.g. Ohm's law")
        photo = st.file_uploader("Textbook or board photo", type=["jpg", "jpeg", "png"])
        if st.button("Load lesson", type="primary", width="stretch"):
            if not topic.strip() and not photo:
                st.warning("Enter a topic or upload a photo.")
            else:
                try:
                    parts = ["Extract 8 to 10 key terms, formulas and concepts for this "
                             f"school or college lesson. Topic: {topic or 'see image'}"]
                    if photo:
                        image = Image.open(io.BytesIO(photo.getvalue()))
                        image.thumbnail((1600, 1600))
                        parts.append(image)
                    with st.spinner("Reading the lesson..."):
                        lesson = ask_gemini(parts, LessonContext)
                    if lesson:
                        st.session_state.terms = lesson.terms[:10]
                        st.session_state.loaded_topic = topic.strip() or "Lesson from photo"
                        clear_suggestions()
                        st.session_state.pop("question", None)
                        st.session_state.pop("feedback", None)
                except Exception as error:
                    st.error(f"Could not open that image. ({error})")
        pills(st.session_state.get("terms", []))
        with st.expander("Voice speed and API key"):
            st.slider("Speaking speed", -30, 30, step=10, key="speed")
            st.text_input("Gemini API key (optional)", type="password", key="typed_key")

    context = ", ".join(st.session_state.get("terms", []))
    style, voice = LANGUAGES[st.session_state.language]

    with capture:
        with st.container(key="card_record", border=True):
            st.markdown("#### 1. Record")
            recording = st.audio_input("Tap the mic, speak at your own pace, then stop",
                                       on_change=clear_suggestions)
            if st.button("Find what I meant", type="primary", width="stretch",
                         disabled=recording is None):
                prompt = (
                    "A student with a speech difficulty recorded this classroom message. "
                    f"Lesson words: {context or 'none loaded'}. {style} "
                    "Return exactly 3 different interpretations, most likely first, as sentences "
                    "the student would say. Use lesson words only where they fit the sounds. "
                    "Do not answer the question or add new ideas. "
                    "If there is no speech, return an empty list.")
                with st.spinner("Listening..."):
                    result = ask_gemini([prompt, audio_part(recording)], Interpretations)
                if result and result.options:
                    st.session_state.options = result.options[:3]
                    st.session_state.choice = st.session_state.message = result.options[0]
                elif result:
                    st.warning("I could not hear any speech. Please record again.")
        with st.container(key="card_quick", border=True):
            st.markdown("#### Say it now")
            grid = st.columns(2)
            chosen = None
            for number, (label, spoken) in enumerate(QUICK.items()):
                if grid[number % 2].button(label, width="stretch"):
                    chosen = spoken[list(LANGUAGES).index(st.session_state.language)]
            if chosen:
                speak(chosen, voice)

    with confirm:
        with st.container(key="card_meanings", border=True):
            st.markdown("#### 2. Choose your meaning")
            if "options" in st.session_state:
                st.radio("Which did you mean?", st.session_state.options,
                         key="choice", on_change=copy_choice)
            else:
                st.info("Record your voice and three possible meanings will appear here.")
        with st.container(key="card_speak", border=True):
            st.markdown("#### 3. Check and speak")
            message = st.text_area("Your message (edit it freely)", key="message", height=90)
            if st.button("Speak this aloud", key="speak_button", width="stretch"):
                speak(message, voice)
            if st.session_state.get("history"):
                with st.expander("Say it again"):
                    for number, (old, old_voice) in enumerate(list(st.session_state.history)):
                        if st.button(old, key=f"old{number}", width="stretch"):
                            speak(old, old_voice)

# ---------- View B: viva practice ----------
else:
    context = ", ".join(st.session_state.get("terms", []))
    examiner, coach = st.columns([1, 1], gap="large")

    with examiner, st.container(key="card_examiner", border=True):
        st.markdown("#### Examiner")
        pills([st.session_state.get("loaded_topic", "No lesson loaded")])
        if not context:
            st.info("Load a lesson under Speak in class first.")
        if st.button("Ask me a question", type="primary", width="stretch",
                     disabled=not context):
            with st.spinner("Thinking of a question..."):
                question = ask_gemini(f"Ask ONE short viva question about: {context}. {style} "
                                      "Reply with the question only.")
            if question:
                st.session_state.question = question
                st.session_state.round = st.session_state.get("round", 0) + 1
                st.session_state.pop("feedback", None)
        if "question" in st.session_state:
            with st.container(key="card_question", border=True):
                big(st.session_state.question)
            if st.button("Read question aloud", width="stretch"):
                speak(st.session_state.question, voice)

    with coach, st.container(key="card_coach", border=True):
        st.markdown("#### Your answer")
        if "question" not in st.session_state:
            st.info("Generate a question to start.")
        else:
            number = st.session_state.round
            spoken = st.audio_input("Answer by voice", key=f"audio{number}")
            typed = st.text_area("Or type your answer", key=f"text{number}", height=90)
            if st.button("Check my answer", type="primary", width="stretch"):
                if not spoken and not typed.strip():
                    st.warning("Record or type an answer first.")
                else:
                    parts = [
                        f"Viva question: {st.session_state.question}. Lesson: {context}. "
                        f"{style} Be a kind teacher. Judge only the content, never the speech, "
                        "accent or fluency. If you cannot understand the answer, say so and do "
                        "not guess. encouragement: what the student got right. improvement: "
                        "a suggested better phrasing. model_answer: a clear short answer.",
                        f"Answer: {typed}" if typed.strip() else audio_part(spoken)]
                    with st.spinner("Checking..."):
                        st.session_state.feedback = ask_gemini(parts, Feedback)
            feedback = st.session_state.get("feedback")
            if feedback:
                st.success(f"**What you got right**\n\n{feedback.encouragement}")
                st.info(f"**Suggested phrasing**\n\n{feedback.improvement}")
                with st.container(key="card_model", border=True):
                    st.markdown("**Model answer**")
                    st.write(feedback.model_answer)
                    if st.button("Hear model answer", width="stretch"):
                        speak(feedback.model_answer, voice)

lesson_name = st.session_state.get("loaded_topic", "General Classroom Mode")
status.markdown(f'<span class="pill">{st.session_state.language} · '
                f'{html.escape(lesson_name)}</span>', unsafe_allow_html=True)
