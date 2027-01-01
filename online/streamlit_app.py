"""Puts the chatbot online with Streamlit Community Cloud. Main file: online/streamlit_app.py

Streamlit only opens the door: the website is in server.py and web/.
Secrets: KNOWLEDGE_KEY opens the knowledge. GROQ_API_KEY for written answers, AI_ANSWERS_PER_DAY (60), GROQ_MODEL.
"""

import os
import sys
from pathlib import Path

import streamlit as st
from starlette.routing import Mount

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

if st.runtime.exists():
    st.info("The assistant is being updated. Please come back in a few minutes.")       # until the app is restarted
else:
    try:
        for name in ("KNOWLEDGE_KEY", "GROQ_API_KEY", "GROQ_MODEL", "AI_ANSWERS_PER_DAY"):
            if name in st.secrets:
                os.environ[name] = str(st.secrets[name])
    except FileNotFoundError:           # no secrets were set
        pass
    from server import website  # noqa: E402

    app = st.App(HERE / "page.py", routes=[Mount("/site", app=website())])
