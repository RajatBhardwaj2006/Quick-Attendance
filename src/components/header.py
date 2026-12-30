import base64
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).resolve().parents[1] / "assets"


@st.cache_data
def _logo_data_uri(path_str: str, mtime: float) -> str:
    data = Path(path_str).read_bytes()
    return f"data:image/png;base64,{base64.b64encode(data).decode('ascii')}"


def _brand(size=48):
    logo = ASSETS / "logo.png"
    if logo.exists():
        uri = _logo_data_uri(str(logo), logo.stat().st_mtime)
        mark = (
            f"<img src='{uri}' alt='Quick Attendance logo' class='brand-logo' "
            f"style='width:{size}px;height:{size}px' />"
        )
    else:
        mark = f"<div class='brand-mark' style='width:{size}px;height:{size}px'>Q</div>"
    st.markdown(
        f"<div class='brand-row'>{mark}"
        "<div><div class='brand-title'>Quick Attendance</div>"
        "<div class='brand-subtitle'>Simple attendance management</div></div></div>",
        unsafe_allow_html=True,
    )


def header_home():
    _brand(52)


def header_dashboard():
    _brand(44)
