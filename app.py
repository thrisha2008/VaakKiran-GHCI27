
import streamlit as st

# Page settings
st.set_page_config(
    page_title="VaakKiran",
    page_icon="💙",
    layout="centered"
)

# Main heading
st.title("💙 VaakKiran")
st.subheader("Every voice deserves to be heard.")

st.write(
    "A classroom communication support tool "
    "designed to make participation easier."
)

st.divider()

# Lesson upload
st.header("📚 Lesson Context")

lesson = st.file_uploader(
    "Upload your textbook page",
    type=["jpg", "jpeg", "png", "pdf"]
)

topic = st.text_input(
    "Or enter your current lesson topic"
)

st.divider()

# Audio input
st.header("🎙️ Share your message")

audio = st.audio_input("Record your message")

st.divider()

# Display submitted information
if lesson:
    st.success("Lesson material uploaded!")

if topic:
    st.info(f"Current topic: {topic}")

if audio:
    st.success("Audio recorded successfully!")
    st.audio(audio)

st.write("---")
st.caption("VaakKiran | GHCI 27 Hackathon")
