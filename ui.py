"""Componentes visuais e utilidades comuns."""
import base64
import re
from pathlib import Path

import pandas as pd

import html

import streamlit as st

import auth
import db

# Paleta da marca Manta (tirada da logo)
AZUL = "#2A6CB6"        # azul da marca
AZUL_ESCURO = "#1F5594"
MARINHO = "#0A2540"     # barra lateral e títulos
AMARELO = "#FFD90A"     # amarelo da marca (usar como destaque, nunca como cor de texto)
VERDE = "#1E8E5A"
VERMELHO = "#C8372D"
CINZA = "#6B7A90"

ASSETS = Path(__file__).parent / "assets"

UNIDADES_MEDIDA = ["un", "cx", "pct", "fd", "rl", "par", "kit", "l", "ml", "kg", "g", "m", "galão", "frasco", "balde"]

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Inter:wght@400;500;600;700&display=swap');
html, body, .stApp {{ font-family: 'Manrope', 'Inter', 'Segoe UI', sans-serif; }}
footer {{ visibility: hidden; }}

/* ---- área principal ---- */
.block-container {{ padding-top: 4.6rem; padding-bottom: 3rem; max-width: 1400px; }}
h1, h2, h3 {{ color:{MARINHO}; letter-spacing:-.01em; }}
/* st.title das telas que ainda não usam o cabeçalho novo ficam no mesmo padrão */
.stApp h1 {{ font-size:1.65rem !important; font-weight:700 !important; line-height:1.15 !important;
            padding:0 0 .8rem 0 !important; margin-bottom:1rem; border-bottom:1px solid #E1E8F2; }}
h3 {{ font-size:1.05rem !important; font-weight:700 !important; margin-top:1.4rem; }}
[data-testid="stCaptionContainer"] {{ color:{CINZA}; }}

/* ---- cabeçalho de página ---- */
.pg-head {{ display:flex; align-items:flex-end; justify-content:space-between; gap:1rem;
           margin:0 0 1.2rem 0; padding-bottom:.9rem; border-bottom:1px solid #E1E8F2; }}
.pg-head .t {{ font-size:1.65rem; font-weight:700; color:{MARINHO}; line-height:1.1; }}
.pg-head .s {{ font-size:.85rem; color:{CINZA}; margin-top:.3rem; }}
.pg-head .tag {{ font-size:.72rem; font-weight:600; color:{AZUL_ESCURO}; background:#E4EEFA;
                border-radius:999px; padding:.25rem .7rem; white-space:nowrap; }}

/* ---- cartões de indicador ---- */
.card {{
    background:#FFFFFF; border:1px solid #E1E8F2; border-radius:12px;
    padding:1rem 1.1rem; margin-bottom:.8rem; min-height:104px;
    box-shadow:0 1px 2px rgba(10,37,64,.04), 0 4px 12px rgba(10,37,64,.04);
    position:relative;
}}
.card::before {{ content:""; position:absolute; left:0; top:14px; bottom:14px; width:4px;
                border-radius:0 4px 4px 0; background:{AZUL}; }}
.card.alerta {{ background:#FFFBEA; border-color:#F6E3A1; }}
.card.alerta::before {{ background:{AMARELO}; }}
.card.ok::before {{ background:{VERDE}; }}
.card.perigo {{ background:#FDF2F1; border-color:#F3C9C5; }}
.card.perigo::before {{ background:{VERMELHO}; }}
.card.inativo {{ background:#F7F9FC; box-shadow:none; opacity:.7; }}
.card.inativo::before {{ background:#C9D2DF; }}
.card .rotulo {{ font-size:.74rem; font-weight:600; color:{CINZA}; text-transform:uppercase; letter-spacing:.04em; }}
.card .valor {{ font-size:1.65rem; font-weight:700; color:{MARINHO}; margin-top:.15rem; }}
.card .nota {{ font-size:.76rem; color:{CINZA}; margin-top:.1rem; }}
.card .nota.up {{ color:{VERDE}; font-weight:600; }}
.card .nota.down {{ color:{VERMELHO}; font-weight:600; }}

/* ---- faixas de aviso ---- */
.aviso {{ display:flex; align-items:center; gap:.6rem; border-radius:10px; padding:.6rem .9rem;
         margin-bottom:.5rem; font-size:.88rem; border:1px solid; }}
.aviso.info {{ background:#EEF4FC; border-color:#CFE0F5; color:{AZUL_ESCURO}; }}
.aviso.alerta {{ background:#FFFBEA; border-color:#F6E3A1; color:#7A5B00; }}
.aviso.perigo {{ background:#FDF2F1; border-color:#F3C9C5; color:#8E2A22; }}
.aviso.ok {{ background:#EDF8F2; border-color:#BFE3CF; color:#16623F; }}

/* ---- etiquetas de status ---- */
.badge {{ display:inline-block; font-size:.72rem; font-weight:600; padding:.15rem .6rem;
         border-radius:999px; line-height:1.4; }}
.badge.azul {{ background:#E4EEFA; color:{AZUL_ESCURO}; }}
.badge.verde {{ background:#E3F4EB; color:#16623F; }}
.badge.amarelo {{ background:#FFF4C2; color:#7A5B00; }}
.badge.vermelho {{ background:#FBE4E1; color:#8E2A22; }}
.badge.cinza {{ background:#EDF1F6; color:#4A5A70; }}

/* ---- abas ---- */
[data-baseweb="tab-list"] {{ gap:.25rem; border-bottom:1px solid #E1E8F2; }}
[data-baseweb="tab"] {{ font-weight:600; padding:.55rem 1rem; }}
[data-baseweb="tab-highlight"] {{ background-color:{AZUL}; height:3px; }}

/* ---- blocos com borda (gráficos, tabelas) ---- */
[data-testid="stVerticalBlockBorderWrapper"] {{ background:#FFFFFF; border-radius:12px;
    box-shadow:0 1px 2px rgba(10,37,64,.04); }}
[data-testid="stDataFrame"] {{ border:1px solid #E1E8F2; border-radius:10px; overflow:hidden; }}
[data-testid="stExpander"] {{ background:#FFFFFF; border:1px solid #E1E8F2 !important; border-radius:10px; }}
[data-testid="stForm"] {{ background:#FFFFFF; border:1px solid #E1E8F2; border-radius:12px;
    box-shadow:0 4px 18px rgba(10,37,64,.06); }}
[data-testid="stMetric"] {{ background:#FFFFFF; border:1px solid #E1E8F2; border-radius:12px; padding:.8rem 1rem; }}
.stButton > button, .stDownloadButton > button {{ border-radius:8px; font-weight:600; }}
button[kind="primary"] {{ background:{AZUL}; border-color:{AZUL}; }}
button[kind="primary"]:hover {{ background:{AZUL_ESCURO}; border-color:{AZUL_ESCURO}; }}

/* ---- barra lateral ---- */
[data-testid="stSidebar"] {{ border-right:0; }}
[data-testid="stSidebarHeader"] {{ padding:1.1rem 1rem .8rem 1rem; border-bottom:3px solid {AMARELO};
    margin-bottom:.6rem; }}
[data-testid="stSidebarNavLink"] {{ border-radius:8px; margin:1px 6px; }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{
    background:rgba(255,255,255,.10); box-shadow: inset 3px 0 0 {AMARELO}; font-weight:600;
}}
.user-box {{ background:rgba(255,255,255,.07); border:1px solid rgba(255,255,255,.10);
    border-radius:10px; padding:.7rem .8rem; margin-bottom:.6rem; }}
.user-box .n {{ font-weight:600; font-size:.9rem; color:#FFFFFF; }}
.user-box .p {{ font-size:.74rem; color:#9FB4CF; margin-top:.1rem; }}

/* ---- login ---- */
.login-topo {{ background:{MARINHO}; border-radius:16px; padding:2rem 1rem 1.5rem 1rem; margin:2.5rem 0 1.2rem 0;
    border-bottom:4px solid {AMARELO}; box-shadow:0 10px 28px rgba(10,37,64,.22); }}
.login-marca {{ width:84px; height:84px; border-radius:20px; display:block; overflow:hidden;
    margin:0 auto 1rem auto; box-shadow:0 6px 18px rgba(0,0,0,.35); }}
.login-marca img {{ width:100%; height:100%; display:block; }}
.login-titulo {{ text-align:center; font-size:1.45rem; font-weight:700; color:#FFFFFF; }}
.login-sub {{ text-align:center; font-size:.88rem; color:#9FB4CF; margin-top:.25rem; }}
.login-rodape {{ text-align:center; font-size:.74rem; color:{CINZA}; margin-top:1.2rem; }}


/* ---- navegação no topo e rodapé (etapa 2A) ---- */
[data-testid="stHeader"] {{ background:#FFFFFF; box-shadow:0 2px 12px rgba(10,37,64,.08); }}
.rodape-marca {{ display:flex; align-items:center; gap:.7rem; }}
.rodape-marca .m {{ width:38px; height:38px; border-radius:10px; background:#FFC700; color:{MARINHO};
    font-weight:800; font-size:1.3rem; display:flex; align-items:center; justify-content:center; }}
.rodape-marca .n {{ font-weight:800; font-size:1.15rem; color:{MARINHO}; line-height:1; }}
.rodape-marca .s {{ font-size:.55rem; letter-spacing:.2em; color:{CINZA}; margin-top:.25rem; }}
.rodape-txt {{ font-size:.8rem; color:#3F4F66; line-height:1.6; margin-top:.8rem; }}
.rodape-tit {{ font-size:.68rem; font-weight:800; letter-spacing:.08em; color:{CINZA}; margin-bottom:.4rem; }}
.rodape-fim {{ font-size:.75rem; color:{CINZA}; }}

/* ---- celular ---- */
@media (max-width: 640px) {{
    .block-container {{ padding:4.2rem .8rem 2rem .8rem; }}
    .pg-head .t, .stApp h1 {{ font-size:1.3rem !important; }}
    .card {{ min-height:0; }}
    .card .valor {{ font-size:1.35rem; }}
}}
</style>
"""


CSS_PADRAO = """
<style>
/* ---- padrão visual único (igual à Visão geral) ---- */
.stApp { background:#F3F6FE; }
/* título de TODA página = faixa azul-marinho com a foto do nadador */
.stApp h1, .pg-head {
    background:__FUNDO__ !important; background-color:#021432 !important;
    color:#FFFFFF !important; border:0 !important; border-bottom:4px solid #FFD90A !important;
    border-radius:18px !important; padding:1.5rem 1.8rem !important; margin:0 0 1.2rem 0 !important;
    min-height:92px; box-shadow:0 2px 10px rgba(10,37,64,.12);
}
.stApp h1 { display:flex; align-items:center; font-size:1.65rem !important; font-weight:800 !important; }
.stApp h1 * { color:#FFFFFF !important; }
.pg-head { display:flex; align-items:center; justify-content:space-between; }
.pg-head .t { color:#FFFFFF !important; font-size:1.65rem; font-weight:800; }
.pg-head .s { color:#C9D8F2 !important; }
.pg-head .tag { background:#FFFFFF !important; color:#0A2540 !important; box-shadow:0 2px 8px rgba(0,0,0,.18); }
/* cartões, blocos e tabelas: cantos 16 e sombra suave */
.card { border-radius:16px; border:1px solid #E3EAF6; box-shadow:0 2px 10px rgba(10,37,64,.07); }
.card::before { display:none; }
.card.ok::before, .card.alerta::before, .card.perigo::before { display:block; }
.card .valor { font-size:1.75rem; font-weight:800; }
[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stForm"], [data-testid="stExpander"],
[data-testid="stMetric"] { border-radius:16px !important; box-shadow:0 2px 10px rgba(10,37,64,.07); }
[data-testid="stDataFrame"] { border-radius:14px; }
/* abas em pílula */
[data-baseweb="tab-list"] { border-bottom:0; gap:.4rem; }
[data-baseweb="tab"] { border-radius:999px; background:#FFFFFF; border:1px solid #E3EAF6; padding:.45rem 1.1rem; }
[data-baseweb="tab"][aria-selected="true"] { background:#021432; color:#FFFFFF; border-color:#021432; }
[data-baseweb="tab"][aria-selected="true"] p { color:#FFFFFF; }
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] { display:none; }
/* botões */
button[kind="primary"] { background:#1374E9; border-color:#1374E9; border-radius:10px; }
button[kind="primary"]:hover { background:#0F5FC2; border-color:#0F5FC2; }
@media (max-width: 640px) {
    .stApp h1, .pg-head { padding:1.1rem 1.1rem !important; min-height:72px; border-radius:14px !important; }
    .stApp h1, .pg-head .t { font-size:1.2rem !important; }
}
</style>
"""


def _estilo_padrao() -> str:
    foto = logo_base64("banner_nadador.jpg")
    fundo = ("linear-gradient(90deg,#021432 0%,#021432 34%,rgba(2,20,50,.55) 56%,rgba(2,20,50,0) 80%),"
             f"url(data:image/jpeg;base64,{foto}) right center/auto 100% no-repeat,#021432") if foto else "#021432"
    return CSS_PADRAO.replace("__FUNDO__", fundo)


def aplicar_estilo():
    st.markdown(CSS + _estilo_padrao(), unsafe_allow_html=True)


def caminho_asset(nome: str) -> str | None:
    """Caminho de um arquivo da pasta assets/ (ou None se não existir)."""
    p = ASSETS / nome
    return str(p) if p.exists() else None


@st.cache_data(show_spinner=False)
def logo_base64(nome: str = "logo_quadrado.png") -> str:
    """Logo em base64 para embutir em HTML (login). Vazio se o arquivo não existir."""
    p = ASSETS / nome
    return base64.b64encode(p.read_bytes()).decode() if p.exists() else ""


def cabecalho(titulo: str, subtitulo: str = "", etiqueta: str = ""):
    """Título da página no padrão novo (substitui st.title)."""
    tag = f"<span class='tag'>{etiqueta}</span>" if etiqueta else ""
    sub = f"<div class='s'>{subtitulo}</div>" if subtitulo else ""
    st.markdown(f"<div class='pg-head'><div><div class='t'>{titulo}</div>{sub}</div>{tag}</div>",
                unsafe_allow_html=True)


def card(rotulo: str, valor, nota: str = "", tipo: str = "", tendencia: str = ""):
    """Cartão de indicador. tipo: '', 'alerta', 'perigo', 'ok', 'inativo'.
    tendencia: 'up' (verde) ou 'down' (vermelho) pinta a linha de nota."""
    st.markdown(
        f"<div class='card {tipo}'><div class='rotulo'>{rotulo}</div>"
        f"<div class='valor'>{valor}</div><div class='nota {tendencia}'>{nota}</div></div>",
        unsafe_allow_html=True,
    )


def aviso(texto: str, tipo: str = "info"):
    """Faixa de aviso. tipo: 'info', 'alerta', 'perigo', 'ok'."""
    st.markdown(f"<div class='aviso {tipo}'>{texto}</div>", unsafe_allow_html=True)


def badge(texto: str, cor: str = "cinza") -> str:
    """HTML de uma etiqueta de status (usar dentro de st.markdown(..., unsafe_allow_html=True)).
    cor: 'azul', 'verde', 'amarelo', 'vermelho', 'cinza'."""
    return f"<span class='badge {cor}'>{texto}</span>"


# ---------------------------------------------------------------------
# Gráficos (Altair) no padrão da marca. Se der qualquer erro, cai no gráfico simples.
# ---------------------------------------------------------------------
_EIXO_MOEDA = ("datum.value >= 1000 ? 'R$ ' + replace(format(datum.value / 1000, '.2~f'), '.', ',') + ' mil'"
               " : 'R$ ' + datum.value")


def _tema(chart):
    return (chart.configure_view(stroke=None)
            .configure_axis(labelColor="#4A5A70", titleColor=CINZA, gridColor="#E8EEF6", domain=False,
                            tickColor="#E8EEF6", labelFontSize=12, labelFont="Manrope")
            .configure_legend(labelColor="#4A5A70", titleColor=CINZA, labelFont="Manrope", orient="top",
                              title=None))


def grafico_barras(df: pd.DataFrame, cat: str, val: str, cor: str = AZUL, topo: int | None = 10,
                   moeda_: bool = True):
    """Barras horizontais ordenadas, com o valor escrito na ponta. df precisa das colunas cat e val."""
    d = df.sort_values(val, ascending=False)
    if topo:
        d = d.head(topo)
    try:
        import altair as alt
        d = d.assign(_fmt=d[val].map(moeda if moeda_ else (lambda v: f"{v:g}".replace(".", ","))))
        eixo = alt.Axis(labelExpr=_EIXO_MOEDA, title=None) if moeda_ else alt.Axis(title=None, tickMinStep=1)
        y = alt.Y(f"{cat}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=240, labelFontSize=12))
        x = alt.X(f"{val}:Q", axis=eixo)
        base = alt.Chart(d)
        barras = base.mark_bar(color=cor, cornerRadiusEnd=4, size=18).encode(
            y=y, x=x, tooltip=[alt.Tooltip(f"{cat}:N", title="Item"), alt.Tooltip("_fmt:N", title="Valor")])
        rotulos = base.mark_text(align="left", baseline="middle", dx=5, color=MARINHO, fontSize=12,
                                 fontWeight=600).encode(y=y, x=x, text="_fmt:N")
        ch = (barras + rotulos).properties(height=max(110, 34 * len(d)), padding={"right": 80, "left": 4})
        st.altair_chart(_tema(ch), theme=None)
    except Exception:
        st.bar_chart(d, x=cat, y=val, color=cor, horizontal=True)


def grafico_mensal(df: pd.DataFrame, mes: str, rotulo_mes: str, val: str, grupo: str,
                   cores: dict[str, str]):
    """Barras empilhadas por mês. df: colunas mes (AAAA-MM), rotulo_mes, val (R$) e grupo."""
    d = df.sort_values(mes)
    try:
        import altair as alt
        ordem = list(dict.fromkeys(d[rotulo_mes]))
        d = d.assign(_fmt=d[val].map(moeda))
        ch = (alt.Chart(d).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3, size=34)
              .encode(x=alt.X(f"{rotulo_mes}:N", sort=ordem, title=None, axis=alt.Axis(labelAngle=0)),
                      y=alt.Y(f"{val}:Q", title=None, axis=alt.Axis(labelExpr=_EIXO_MOEDA)),
                      color=alt.Color(f"{grupo}:N", scale=alt.Scale(domain=list(cores), range=list(cores.values()))),
                      tooltip=[alt.Tooltip(f"{rotulo_mes}:N", title="Mês"), alt.Tooltip(f"{grupo}:N", title="Tipo"),
                               alt.Tooltip("_fmt:N", title="Valor")])
              .properties(height=280))
        st.altair_chart(_tema(ch), theme=None)
    except Exception:
        st.bar_chart(d.pivot_table(index=rotulo_mes, columns=grupo, values=val, aggfunc="sum").loc[
            list(dict.fromkeys(d[rotulo_mes]))])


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


def rodape(cadastros: list, admin: list, atalhos: list, usuario: dict, sair):
    """Rodapé claro (sem faixa azul): marca, links de Cadastros / Administração / Atalhos e Sair.
    As listas recebem objetos st.Page (podem estar ocultos no menu do topo)."""
    st.markdown("<div style='height:2rem'></div>", unsafe_allow_html=True)
    st.divider()
    c0, c1, c2, c3 = st.columns([2.2, 1, 1, 1])
    with c0:
        st.markdown("<div class='rodape-marca'><div class='m'>M</div><div><div class='n'>MANTA"
                    "<span style='color:#FFC700'>.</span></div><div class='s'>GESTÃO OPERACIONAL</div></div></div>"
                    "<div class='rodape-txt'>Uma gestão mais simples. Compras, estoque e operações num só lugar.</div>",
                    unsafe_allow_html=True)
    for col, titulo, paginas in ((c1, "CADASTROS", cadastros), (c2, "ADMINISTRAÇÃO", admin), (c3, "ATALHOS", atalhos)):
        with col:
            st.markdown(f"<div class='rodape-tit'>{titulo}</div>", unsafe_allow_html=True)
            for p in paginas:
                st.page_link(p, label=p.title, icon=p.icon)
    f1, f2 = st.columns([4, 1])
    with f1:
        nome = html.escape(str(usuario.get("nome", "")))
        st.markdown(f"<div class='rodape-fim'>Manta Escola de Natação · conectado como <b>{nome}</b></div>",
                    unsafe_allow_html=True)
    with f2:
        if st.button("Sair", width="stretch", icon=":material/logout:", key="rodape_sair"):
            sair()
