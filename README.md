# VaakKiran – Giving Every Student a Voice

**GHCI 27 Hackathon | Track 2: Accessible Learning**

> Every student should get a chance to ask questions, share ideas and participate in class.

## What is VaakKiran?

Imagine being in a classroom where you know the answer but find it difficult to communicate it because of a speech impairment.

You might have a doubt, want to answer a teacher's question or participate in a lab viva, but by the time you type everything out, the class has already moved on.

This is the problem we want to address through **VaakKiran**.

VaakKiran is an AI-based classroom communication support tool designed for students with speech difficulties. It uses the current lesson as context to help interpret unclear speech and turn the student's intended message into spoken words.

Our aim is simple: make classroom participation easier and more accessible.

## How does it work?

VaakKiran follows four main stages:

1. **Lesson Context:** The student uploads a textbook page, a photo of the board or enters the current lesson topic. The app identifies important terms, concepts and formulas.

2. **Audio Input:** The student records a short voice message. The system considers the audio along with the available lesson context and speech preferences.

3. **AI Interpretation:** The AI suggests possible meanings for the recorded message using the audio and lesson vocabulary.

4. **Voice Output:** The student reviews and confirms the intended message. Once confirmed, the app converts it into speech so it can be shared with the teacher or class.

The student remains in control of what gets spoken.

## Key Features

- **Context-Based Speech Support:** Uses lesson-related words and concepts to help interpret unclear classroom messages.
- **Multiple Suggestions:** Displays possible interpretations so students can choose or correct the intended message.
- **Text-to-Speech:** Converts confirmed messages into spoken words.
- **Multilingual Support:** We aim to support English, Kannada-English and Hindi-English communication.
- **Viva Practice:** Students can practise answering questions based on their uploaded study material and receive AI-generated feedback.
- **Quick Responses:** Includes ready-to-use messages such as "I have a doubt", "Please repeat the question" and "Give me a moment".

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | Python, Streamlit |
| AI and audio understanding | Google Gemini API |
| Text-to-Speech | Microsoft Edge-TTS |
| Programming language | Python |
| Version control | GitHub |

*The AI model and supported languages will be finalised based on availability and testing.*

## Project Structure

```text
VaakKiran-GHCI27/
│
├── app.py
├── requirements.txt
├── README.md
│
└── assets/
    └── screenshots/
```

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-USERNAME/VaakKiran-GHCI27.git
cd VaakKiran-GHCI27
```

### 2. Install the required packages

```bash
pip install -r requirements.txt
```

### 3. Run the application

```bash
streamlit run app.py
```

Add your Google AI API key through the application's secure configuration to enable the AI features.

## What makes VaakKiran different?

We are focusing on something beyond simply converting speech into text.

In a classroom, the topic being taught matters. A student discussing a physics experiment is likely to use different words from someone asking a question in a biology lesson.

VaakKiran explores how this lesson context can help the AI understand what a student is trying to communicate.

We also believe that the student should always have the final say before a message is spoken.

## Our Goal

We want to explore how AI can make classrooms more inclusive, where students with speech difficulties can participate in discussions, ask questions and express what they know without feeling left out.

**VaakKiran – Every voice deserves to be heard.** 💙

---

*Built as part of the GHCI 27 Hackathon.*
