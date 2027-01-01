"""Shows the website in the whole window, above a thin strip where Streamlit puts its badge."""

import streamlit as st

st.set_page_config(page_title="IUB Student Guide", page_icon="🎓", layout="wide")
st.markdown(
    """
    <style>
      header[data-testid="stHeader"], footer { display: none; }
      .stApp { overflow: hidden; }
      .site { position: fixed; inset: 0; width: 100vw; height: calc(100dvh - 36px); border: 0; z-index: 10; background: #fff; }
      .strip { position: fixed; inset: auto 0 0 0; height: 36px; z-index: 10; display: flex; align-items: center; padding: 0 130px 0 18px;
               background: #f4f6f9; color: #5b6377; border-top: 1px solid #dcdfe6; font-size: 13px; white-space: nowrap; overflow: hidden; }
    </style>
    <iframe class="site" src="site/" title="IUB Student Guide"></iframe>
    <div class="strip">Student project by Ayesha Yousaf. Not an official IUB service.</div>
    """,
    unsafe_allow_html=True,
)
