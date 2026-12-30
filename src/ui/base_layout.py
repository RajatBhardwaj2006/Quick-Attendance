import streamlit as st
def apply_base_style():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap');
    :root{--bg:#F5F7FB;--surface:#fff;--primary:#3157D5;--text:#17233C;--muted:#68758D;--border:#E2E8F0}
    .stApp{background:var(--bg);color:var(--text)}
    header[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stDecoration"],[data-testid="stStatusWidget"],#MainMenu,footer{display:none!important;visibility:hidden!important;height:0!important}
    html,body,[class*="css"]{font-family:'DM Sans',sans-serif}
    .block-container,.stMainBlockContainer{max-width:1100px;padding-top:1.75rem!important;padding-bottom:3rem}
    h1,h2,h3{font-family:'Manrope',sans-serif!important;color:var(--text)!important}
    p,label,.stCaption{color:var(--muted)}
    .brand-row{display:flex;align-items:center;gap:14px}
    .brand-logo{border-radius:12px;display:block;flex-shrink:0;box-shadow:0 4px 12px rgba(49,87,213,.22)}
    .brand-title{font-family:Manrope,sans-serif;font-size:1.55rem;font-weight:800;color:var(--text);line-height:1.15}
    .brand-subtitle{font-size:.85rem;color:var(--muted)}
    .brand-mark{width:48px;height:48px;border-radius:12px;background:#E8EEFF;color:var(--primary);display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:800}
    .hero-copy{text-align:center;margin:2.4rem 0 1.5rem}.hero-copy span{font-size:.8rem;font-weight:700;letter-spacing:.12em;color:var(--primary)}
    .hero-copy h1{margin:.35rem 0}.hero-copy p{font-size:1rem}
    div[data-testid="stVerticalBlockBorderWrapper"]{background:var(--surface);border:1px solid var(--border);border-radius:16px}
    div[data-testid="stTextInput"] input{background:#fff;color:var(--text);border:1px solid var(--border);border-radius:10px;min-height:44px}
    div[data-testid="stTextInput"] label{color:var(--text);font-weight:600}
    .stButton>button,.stFormSubmitButton>button,.stPopover>button{border-radius:10px;min-height:42px;font-weight:700}
    .stButton>button[kind="primary"],.stFormSubmitButton>button[kind="primary"],button[data-testid="stBaseButton-primary"],button[data-testid="stBaseButton-primaryFormSubmit"]{background:var(--primary);color:#fff!important;border:1px solid var(--primary)}
    .stButton>button[kind="primary"] p,.stFormSubmitButton>button[kind="primary"] p,button[data-testid="stBaseButton-primary"] p,button[data-testid="stBaseButton-primaryFormSubmit"] p,button[data-testid="stBaseButton-primary"] span,button[data-testid="stBaseButton-primaryFormSubmit"] span{color:#fff!important}
    .stButton>button[kind="secondary"],.stFormSubmitButton>button[kind="secondary"],.stPopover>button{background:#fff;color:var(--text)!important;border:1px solid var(--border)}
    .stButton>button[kind="secondary"] p,.stPopover>button p{color:var(--text)!important}
    div[data-testid="stMetric"]{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:12px 14px}
    .code-badges{display:flex;flex-wrap:wrap;gap:8px;margin:2px 0 12px 0;align-items:center}
    .code-badge{display:inline-flex;align-items:center;gap:5px;padding:6px 12px;border-radius:8px;font-size:.9rem;line-height:1.2}
    .code-badge strong{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.96rem;letter-spacing:.05em}
    .code-badge.subject-code{background:#F1F5F9;color:#17233C;border:1px solid #CBD5E1}
    .code-badge.join-code{background:#E8EEFF;color:#1E3A8A;border:1.5px solid #3157D5}
    .code-badge.section-tag{background:#fff;color:#475569;border:1px solid #E2E8F0}
    .code-badge.schedule-tag{background:#F8FAFC;color:#334155;border:1px solid #CBD5E1}
    .code-badge.window-open{background:#DCFCE7;color:#166534;border:1px solid #86EFAC}
    .code-badge.window-before{background:#FEF3C7;color:#92400E;border:1px solid #FCD34D}
    .code-badge.window-closed{background:#FEE2E2;color:#991B1B;border:1px solid #FCA5A5}
    hr{border-color:var(--border)}
    </style>""",unsafe_allow_html=True)
