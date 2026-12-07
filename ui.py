"""Componentes visuais e utilidades comuns."""
import re

import pandas as pd

import streamlit as st

import auth
import db

AZUL = "#0B4F9C"
AMARELO = "#F5C400"

UNIDADES_MEDIDA = ["un", "cx", "pct", "fd", "rl", "par", "kit", "l", "ml", "kg", "g", "m", "galão", "frasco", "balde"]

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, .stApp {{ font-family: 'Inter', 'Segoe UI', sans-serif; }}

/* ---- área principal ---- */
.block-container {{ padding-top: 2rem; padding-bottom: 3rem; max-width: 1400px; }}
h1, h2, h3 {{ color:#0A2540; letter-spacing:-.01em; }}
h3 {{ font-size:1.05rem !important; font-weight:700 !important; margin-top:1.4rem; }}
[data-testid="stCaptionContainer"] {{ color:#6B7A90; }}

/* ---- cabeçalho de página ---- */
.pg-head {{ display:flex; align-items:flex-end; justify-content:space-between;
           margin:0 0 1.2rem 0; padding-bottom:.9rem; border-bottom:1px solid #E3EAF4; }}
.pg-head .t {{ font-size:1.65rem; font-weight:700; color:#0A2540; line-height:1.1; }}
.pg-head .s {{ font-size:.85rem; color:#6B7A90; margin-top:.3rem; }}
.pg-head .tag {{ font-size:.72rem; font-weight:600; color:#0B4F9C; background:#E6EFFB;
                border-radius:999px; padding:.25rem .7rem; }}

/* ---- cartões de indicador ---- */
.card {{
    background:#FFFFFF; border:1px solid #E3EAF4; border-radius:12px;
    padding:1rem 1.1rem; margin-bottom:.8rem; min-height:104px;
    box-shadow:0 1px 2px rgba(10,37,64,.04), 0 4px 12px rgba(10,37,64,.04);
    position:relative;
}}
.card::before {{ content:""; position:absolute; left:0; top:14px; bottom:14px; width:4px;
                border-radius:0 4px 4px 0; background:{AZUL}; }}
.card.alerta {{ background:#FFFBEA; border-color:#F6E3A1; }}
.card.alerta::before {{ background:{AMARELO}; }}
.card.inativo {{ background:#F7F9FC; box-shadow:none; opacity:.7; }}
.card.inativo::before {{ background:#C9D2DF; }}
.card .rotulo {{ font-size:.74rem; font-weight:600; color:#6B7A90; text-transform:uppercase; letter-spacing:.04em; }}
.card .valor {{ font-size:1.65rem; font-weight:700; color:#0A2540; margin-top:.15rem; }}
.card .nota {{ font-size:.76rem; color:#6B7A90; margin-top:.1rem; }}

/* ---- blocos com borda (gráficos, tabelas) ---- */
[data-testid="stVerticalBlockBorderWrapper"] {{ background:#FFFFFF; border-radius:12px;
    box-shadow:0 1px 2px rgba(10,37,64,.04); }}
[data-testid="stDataFrame"] {{ border:1px solid #E3EAF4; border-radius:10px; overflow:hidden; }}
[data-testid="stExpander"] {{ background:#FFFFFF; border:1px solid #E3EAF4 !important; border-radius:10px; }}
[data-testid="stForm"] {{ background:#FFFFFF; border:1px solid #E3EAF4; border-radius:12px;
    box-shadow:0 4px 18px rgba(10,37,64,.06); }}
.stButton > button, .stDownloadButton > button {{ border-radius:8px; font-weight:600; }}
button[kind="primary"] {{ background:{AZUL}; border-color:{AZUL}; }}

/* ---- barra lateral ---- */
[data-testid="stSidebar"] {{ border-right:0; }}
[data-testid="stSidebarNav"]::before {{
    content:"MANTA  ·  Gestão Operacional"; display:block; color:#FFFFFF; font-weight:700;
    font-size:1rem; letter-spacing:.02em; padding:.9rem 1rem .8rem 1rem; margin-bottom:.4rem;
    border-bottom:3px solid {AMARELO};
}}
[data-testid="stSidebarNavLink"] {{ border-radius:8px; margin:1px 6px; }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{
    background:rgba(255,255,255,.10); box-shadow: inset 3px 0 0 {AMARELO}; font-weight:600;
}}
.user-box {{ background:rgba(255,255,255,.07); border:1px solid rgba(255,255,255,.10);
    border-radius:10px; padding:.7rem .8rem; margin-bottom:.6rem; }}
.user-box .n {{ font-weight:600; font-size:.9rem; color:#FFFFFF; }}
.user-box .p {{ font-size:.74rem; color:#9FB4CF; margin-top:.1rem; }}

/* ---- login ---- */
.login-marca {{ width:54px; height:54px; border-radius:14px; background:{AMARELO}; color:#0A2540;
    font-weight:800; font-size:1.7rem; display:flex; align-items:center; justify-content:center;
    margin:3.2rem auto .9rem auto; box-shadow:0 6px 18px rgba(10,37,64,.18); }}
.login-titulo {{ text-align:center; font-size:1.5rem; font-weight:700; color:#0A2540; }}
.login-sub {{ text-align:center; font-size:.85rem; color:#6B7A90; margin:.25rem 0 1.2rem 0; }}
</style>
"""


def aplicar_estilo():
    st.markdown(CSS, unsafe_allow_html=True)


def cabecalho(titulo: str, subtitulo: str = "", etiqueta: str = ""):
    """Título da página no padrão novo (substitui st.title)."""
    tag = f"<span class='tag'>{etiqueta}</span>" if etiqueta else ""
    sub = f"<div class='s'>{subtitulo}</div>" if subtitulo else ""
    st.markdown(f"<div class='pg-head'><div><div class='t'>{titulo}</div>{sub}</div>{tag}</div>",
                unsafe_allow_html=True)


def card(rotulo: str, valor, nota: str = "", tipo: str = ""):
    st.markdown(
        f"<div class='card {tipo}'><div class='rotulo'>{rotulo}</div>"
        f"<div class='valor'>{valor}</div><div class='nota'>{nota}</div></div>",
        unsafe_allow_html=True,
    )


def filtro_unidade(chave: str, incluir_central: bool = False):
    """Seletor 'Todas as unidades / unidade específica'.
    Gerente fica travado na própria unidade. Devolve (id ou None, nome)."""
    u = auth.usuario_atual()
    if u["perfil"] == "gerente":
        st.caption(f"Unidade: **{u['local_nome']}**")
        return u["local_id"], u["local_nome"]
    df = db.locais(incluir_central=incluir_central)
    opcoes = ["Todas as unidades"] + df["nome"].tolist()
    escolha = st.selectbox("Unidade", opcoes, key=chave)
    if escolha == "Todas as unidades":
        return None, escolha
    return int(df.loc[df["nome"] == escolha, "id"].iloc[0]), escolha


def moeda(v) -> str:
    """Formata no padrão brasileiro: R$ 1.234,56"""
    try:
        return "R$ " + f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "—"


def somente_numeros(txt: str | None) -> str:
    return re.sub(r"\D", "", txt or "")


def cnpj_valido(cnpj: str) -> bool:
    c = somente_numeros(cnpj)
    if len(c) != 14 or c == c[0] * 14:
        return False
    def dv(base, pesos):
        s = sum(int(d) * p for d, p in zip(base, pesos))
        r = s % 11
        return "0" if r < 2 else str(11 - r)
    p1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    p2 = [6] + p1
    d1 = dv(c[:12], p1)
    d2 = dv(c[:12] + d1, p2)
    return c[12:] == d1 + d2


def formatar_cnpj(cnpj: str | None) -> str:
    c = somente_numeros(cnpj)
    if len(c) != 14:
        return cnpj or ""
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"


def valor(registro, campo: str, padrao=None):
    """Lê um campo de um registro tratando vazio/NaN como 'padrao'."""
    if registro is None:
        return padrao
    v = registro[campo]
    try:
        if v is None or pd.isna(v):
            return padrao
    except (TypeError, ValueError):
        pass
    return v


def vazio_para_none(v):
    if v is None:
        return None
    if isinstance(v, str) and not v.strip():
        return None
    return v.strip() if isinstance(v, str) else v


def sem_permissao():
    st.error("Você não tem permissão para acessar esta página.")
    st.stop()
