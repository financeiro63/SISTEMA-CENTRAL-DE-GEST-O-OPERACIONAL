"""Dashboard principal."""
import html
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import auth
import db
import ui
from telas import estoque, solicitacoes

MESES = ["", "Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
ROTULO_TIPO = {"produto": "Produtos", "servico": "Serviços"}
MESES_LONGOS = ["", "janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
                "setembro", "outubro", "novembro", "dezembro"]

_CSS_DASH = """<style>
.dash-banner{display:flex;justify-content:space-between;align-items:center;gap:1rem;border-radius:18px;
 min-height:170px;align-items:flex-start;padding:1.3rem 2rem;margin:0;box-shadow:0 2px 10px rgba(10,37,64,.07);}
.dash-ola{font-size:2rem;font-weight:800;line-height:1.1;color:#0A1F44;}
.dash-sub{font-size:1.05rem;color:#4A5A70;margin-top:.4rem;}
.dash-data{display:flex;align-items:center;gap:.5rem;font-size:.9rem;font-weight:700;color:#0A1F44;background:#fff;
 border-radius:14px;padding:.65rem 1.1rem;white-space:nowrap;box-shadow:0 2px 10px rgba(10,37,64,.12);}
.kp{position:relative;background:#fff;border-radius:16px;padding:1rem 1.1rem;min-height:128px;margin-bottom:.9rem;overflow:hidden;
 box-shadow:0 2px 10px rgba(10,37,64,.07);border:1px solid #E3EAF6;}
.kp.escuro{background:linear-gradient(135deg,#021432,#0A2A5E);border-color:#021432;}
.kp-ic{position:absolute;left:1.1rem;top:1rem;width:42px;height:42px;border-radius:50%;background:#E6F0FE;
 display:flex;align-items:center;justify-content:center;}
.kp.escuro .kp-ic{background:#1374E9;}
.kp-c{margin-left:54px;position:relative;z-index:2;}
.kp-d,.kp-n{white-space:nowrap;}
.kp-n{font-size:.7rem;}
.kp-t{font-size:.95rem;font-weight:600;color:#16233A;}
.kp.escuro .kp-t{color:#E8EFFB;}
.kp-v{white-space:nowrap;font-size:1.75rem;font-weight:800;color:#0A1F44;line-height:1.15;margin-top:.15rem;}
.kp.escuro .kp-v{color:#fff;}
.kp-d{font-size:.82rem;font-weight:700;margin-top:.35rem;color:#12A150;}
.kp-d.neg{color:#E0392B;} .kp-d.neu{color:#7A8AA3;font-weight:600;}
.kp-n{font-size:.72rem;color:#7A8AA3;margin-top:.1rem;}
.kp.escuro .kp-n{color:#B9C7E0;}
.kp-sp{position:absolute;right:0;bottom:0;width:46%;height:52%;z-index:1;opacity:.9;}
.kp-sp svg{width:100%;height:100%;display:block;}
.st-key-topo_dash{position:relative;}
.dash-data{align-self:flex-start;margin-top:1.6rem;}
.dash-banner{box-sizing:border-box;}
.st-key-f_mes,.st-key-f_uni{position:absolute;top:112px;width:190px;z-index:6;}
.st-key-f_uni{left:calc(2rem + 36.5rem);} .st-key-f_mes{left:calc(2rem + 36.5rem + 202px);}
.st-key-f_mes [data-testid="stWidgetLabel"],.st-key-f_uni [data-testid="stWidgetLabel"]{display:none;}
.st-key-f_mes [data-baseweb="select"]>div,.st-key-f_uni [data-baseweb="select"]>div{background-color:#fff;border:0;
 border-radius:14px;font-weight:700;font-size:.9rem;height:44px;min-height:44px;box-shadow:0 2px 10px rgba(10,37,64,.18);}
.st-key-topo_dash [data-testid="stTabs"]{margin-top:-4.6rem;position:relative;z-index:4;}
.st-key-topo_dash [role="tablist"]{padding-left:2rem;}
.st-key-topo_dash [role="tabpanel"]{padding-top:2.2rem;}
@media (max-width:900px){
 .st-key-f_mes,.st-key-f_uni{position:static;width:auto;margin:.3rem 0;left:auto;right:auto;}
 .st-key-topo_dash [data-testid="stTabs"]{margin-top:0;}
 .st-key-topo_dash [role="tablist"]{padding-left:0;}
 .st-key-topo_dash [role="tabpanel"]{padding-top:1rem;}
 .dash-banner{min-height:150px;}
}
.bx-h{display:flex;align-items:center;gap:.7rem;margin-bottom:.4rem;}
.bx-ic{width:38px;height:38px;border-radius:50%;background:#E6F0FE;display:flex;align-items:center;justify-content:center;flex:none;}
.bx-t{font-weight:800;font-size:1.02rem;color:#0A1F44;line-height:1.15;}
.bx-s{font-size:.78rem;color:#6B7A92;}
.ln-svg{width:100%;height:auto;display:block;}
.dn-wrap{display:flex;align-items:center;gap:1.2rem;flex-wrap:wrap;}
.dn-wrap svg{width:210px;height:210px;flex:none;}
.dn-leg{flex:1;min-width:150px;}
.dn-li{display:flex;align-items:center;gap:.55rem;font-size:.88rem;color:#16233A;padding:.28rem 0;}
.dn-li i{width:11px;height:11px;border-radius:50%;flex:none;display:block;}
.dn-li span{flex:1;} .dn-li b{font-weight:700;}
.tp-i{display:grid;grid-template-columns:24px minmax(0,1.3fr) minmax(0,1.5fr) auto;gap:.6rem;align-items:center;
 padding:.42rem 0;font-size:.88rem;color:#16233A;}
.tp-n{width:22px;height:22px;border-radius:50%;background:#EEF2F9;color:#5A6B85;font-size:.72rem;font-weight:700;
 display:flex;align-items:center;justify-content:center;}
.tp-nm{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.tp-b{height:7px;background:#E8EEF8;border-radius:99px;overflow:hidden;}
.tp-b>div{height:100%;background:#4C9BF0;border-radius:99px;}
.tp-v{font-weight:700;text-align:right;}
.un-i{display:grid;grid-template-columns:minmax(0,.8fr) minmax(0,1.7fr) auto;gap:.6rem;align-items:center;
 padding:.38rem 0;font-size:.88rem;color:#16233A;}
.un-b{height:10px;background:#E8EEF8;border-radius:99px;overflow:hidden;}
.un-b>div{height:100%;background:#0B4FB3;border-radius:99px;}
.st-key-alerta_ped{background-color:#DCE8FC;background-image:linear-gradient(135deg,#E2ECFE,#D2E1FC);
 border-radius:16px;padding:1.2rem 1.3rem;min-height:300px;box-shadow:0 2px 10px rgba(10,37,64,.07);position:relative;}
.st-key-alerta_ped .al-box{position:absolute;right:1.2rem;bottom:1.1rem;width:104px;}
.al-tt{font-weight:800;font-size:1.05rem;color:#0A1F44;}
.al-tx{font-size:1rem;color:#16233A;margin:.9rem 0 1.1rem 0;max-width:62%;line-height:1.35;}
.st-key-alerta_ped a[data-testid="stPageLink-NavLink"]{background:#021432;border-radius:999px;width:fit-content;padding:.45rem 1.1rem;}
.st-key-alerta_ped a[data-testid="stPageLink-NavLink"] *{color:#fff !important;font-weight:700;}
</style>"""


def _rot(m: str) -> str:
    return f"{MESES[int(m[5:])]}/{m[:4]}"


def _md(txt, **k):
    """st.markdown que protege o 'R$' (o Streamlit pode ler dois $ como fórmula)."""
    if k.get("unsafe_allow_html"):
        txt = txt.replace("$", "&#36;")
    return st.markdown(txt, **k)


def _rot_longo(m: str) -> str:
    return f"{MESES_LONGOS[int(m[5:])].capitalize()} de {m[:4]}"


def _saudacao() -> str:
    h = datetime.now(ZoneInfo("America/Sao_Paulo")).hour
    return "Bom dia" if h < 12 else ("Boa tarde" if h < 18 else "Boa noite")


def _hoje() -> str:
    d = datetime.now(ZoneInfo("America/Sao_Paulo"))
    dias = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
    return f"{dias[d.weekday()]}, {d.day} de {MESES_LONGOS[d.month]} de {d.year}"


def _banner():
    u = auth.usuario_atual() or {}
    nome = html.escape(str(u.get("nome") or "").split(" ")[0])
    foto = ui.logo_base64("banner_nadador.jpg")
    fundo = ("linear-gradient(90deg,#F2F6FE calc(100% - 585px),rgba(242,246,254,0) calc(100% - 400px)),"
             f"url(data:image/jpeg;base64,{foto}) right center/auto 100% no-repeat,#F2F6FE") if foto else "#F2F6FE"
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo"))
    data = f"{hoje.day} de {MESES_LONGOS[hoje.month]} de {hoje.year}"
    cal = ("<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='#0A1F44' stroke-width='2' "
           "stroke-linecap='round'><rect x='3' y='5' width='18' height='16' rx='3'/><path d='M3 10h18M8 3v4M16 3v4'/></svg>")
    _md(f"<div class='dash-banner' style=\"background:{fundo}\"><div>"
        f"<div class='dash-ola'>Olá{', ' + nome if nome else ''}! 👋</div>"
        f"<div class='dash-sub'>Veja como está a sua operação hoje.</div></div>"
        f"<div class='dash-data'>{cal}{data}</div></div>", unsafe_allow_html=True)


def render():
    st.markdown(_CSS_DASH, unsafe_allow_html=True)
    try:                                   # container com chave: permite posicionar filtros e abas sobre o banner
        topo = st.container(key="topo_dash")
    except TypeError:
        topo = st.container()
    with topo:
        _banner()
        try:
            c_uni, c_mes = st.container(key="f_uni"), st.container(key="f_mes")
        except TypeError:
            c_uni, c_mes = st.container(), st.container()
        with c_uni:
            unidade_id, unidade_nome = ui.filtro_unidade("dash_unidade")
        filtro_nf = "" if unidade_id is None else "and n.unidade_id = :u"
        params = {"u": unidade_id}
        meses = db.query(f"""select distinct to_char(data_emissao, 'YYYY-MM') as mes
                             from nfe n where 1=1 {filtro_nf} order by 1 desc""", params)["mes"].tolist()
        mes = None
        with c_mes:
            if meses:
                mes = st.selectbox("Mês de emissão", meses, format_func=_rot, key="dash_mes")

        aba_res, aba_comp, aba_est, aba_cat = st.tabs([":material/bar_chart: Visão geral", ":material/shopping_cart: Compras",
                                                       ":material/inventory_2: Estoque", ":material/category: Categorias"])
        nf = _nfs_do_mes(mes, filtro_nf, params) if mes else None
        anterior = _total_mes_anterior(meses, mes, filtro_nf, params) if mes else None

        with aba_res:
            _aba_resumo(unidade_id, unidade_nome, filtro_nf, params, nf, mes, anterior)
        with aba_comp:
            _aba_compras(nf, mes)
        with aba_est:
            _aba_estoque(unidade_id)
        with aba_cat:
            _aba_categorias(unidade_id, unidade_nome)


# ---------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------
def _nfs_do_mes(mes, filtro_nf, params):
    return db.query(
        f"""select l.nome as unidade, coalesce(nullif(f.nome_fantasia, ''), f.razao_social) as fornecedor,
                   n.tipo, n.valor_total::float as valor, n.conferir
            from nfe n join locais l on l.id = n.unidade_id
            join fornecedores f on f.id = n.fornecedor_id
            where to_char(n.data_emissao, 'YYYY-MM') = :m {filtro_nf}""",
        {**params, "m": mes})


def _total_mes_anterior(meses, mes, filtro_nf, params):
    i = meses.index(mes)
    if i + 1 >= len(meses):
        return None, None
    ant = meses[i + 1]
    v = db.query_one(
        f"""select coalesce(sum(valor_total), 0)::float as v from nfe n
            where to_char(data_emissao, 'YYYY-MM') = :m {filtro_nf}""",
        {**params, "m": ant})["v"]
    return ant, v


def _pendencias():
    """(pedidos pendentes, itens novos esperando decisão). Só para quem decide pedidos."""
    if not auth.tem_perfil("gestor", "compras"):
        return None
    try:
        r = db.query_one(solicitacoes.SQL_CONTAGEM)
        return int(r["pedidos"]), int(r["novos"])
    except Exception:
        return None


def _resumo_estoque(unidade_id):
    """Itens em falta / abaixo do mínimo na Central (visão nova de estoque). None se indisponível."""
    filtro = "" if unidade_id is None else "and v.unidade_id = :u"
    try:
        r = db.query_one(
            f"""select count(*) as itens,
                       count(*) filter (where v.saldo <= 0) as em_falta,
                       count(*) filter (where v.saldo > 0 and p.estoque_minimo > 0
                                          and v.saldo <= p.estoque_minimo) as baixo
                from vw_estoque_unidade v join produtos p on p.id = v.produto_id and p.ativo
                where 1=1 {filtro}""", {"u": unidade_id})
        return int(r["itens"]), int(r["em_falta"]), int(r["baixo"])
    except Exception:
        return None


# ---------------------------------------------------------------------
# Abas
# ---------------------------------------------------------------------
_ICONES = {
    "carrinho": "<path d='M3 4h2l2.2 10.4a2 2 0 0 0 2 1.6h7.6a2 2 0 0 0 2-1.5L20 8H6'/><circle cx='9.5' cy='20' r='1.3'/><circle cx='17' cy='20' r='1.3'/>",
    "nota": "<path d='M7 3h8l4 4v14H7z'/><path d='M15 3v4h4M10 12h6M10 16h6'/>",
    "caixa": "<path d='M12 3l8 4v10l-8 4-8-4V7z'/><path d='M4 7l8 4 8-4M12 11v10'/>",
    "predio": "<path d='M4 21V8l6-4v17M10 21V10l10 3v8M3 21h18'/><path d='M7 11h0M7 15h0M14 15h0M17 16h0'/>",
    "lampada": "<path d='M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2V16h5v-.1c0-.8.4-1.5 1-2A6 6 0 0 0 12 3z'/>",
    "sino": "<path d='M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 21h4'/>",
    "troféu": "<path d='M8 4h8v5a4 4 0 0 1-8 0zM8 6H4v1a4 4 0 0 0 4 4M16 6h4v1a4 4 0 0 1-4 4M12 13v4M8 20h8M10 17h4'/>",
    "barras": "<path d='M5 20V11M12 20V5M19 20v-8'/>",
    "rosca": "<path d='M12 3a9 9 0 1 0 9 9h-9z'/><path d='M15 3.5A9 9 0 0 1 20.5 9H15z'/>",
}


def _ic(nome, cor="#1374E9", t=20):
    return (f"<svg width='{t}' height='{t}' viewBox='0 0 24 24' fill='none' stroke='{cor}' stroke-width='1.9' "
            f"stroke-linecap='round' stroke-linejoin='round'>{_ICONES[nome]}</svg>")


def _suave(pts):
    """Curva suave (Catmull-Rom → Bézier) por uma lista de pontos."""
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for k in range(len(pts) - 1):
        p0 = pts[k - 1] if k > 0 else pts[k]
        p1, p2 = pts[k], pts[k + 1]
        p3 = pts[k + 2] if k + 2 < len(pts) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}"
    return d


_seq = [0]


def _spark(vals, cor, barras=False):
    """Mini-gráfico do cartão (SVG). Curva com área, ou barras."""
    vals = [float(v) for v in vals]
    if len(vals) < 2:
        return ""
    _seq[0] += 1
    gid = f"g{_seq[0]}"
    W, H = 200, 80
    lo, hi = (0.0, max(vals) or 1.0) if barras else (min(vals), max(vals))
    span = (hi - lo) or 1.0
    if barras:
        bw = W / (len(vals) * 1.6)
        gap = (W - bw * len(vals)) / (len(vals) - 1)
        rs = "".join(
            f"<rect x='{k * (bw + gap):.1f}' y='{H - max(6, (v - lo) / span * (H - 10)):.1f}' width='{bw:.1f}' "
            f"height='{max(6, (v - lo) / span * (H - 10)):.1f}' rx='3' fill='{cor}' opacity='{.35 + .65 * (k + 1) / len(vals):.2f}'/>"
            for k, v in enumerate(vals))
        return f"<svg viewBox='0 0 {W} {H}' preserveAspectRatio='none'>{rs}</svg>"
    pts = [(k * W / (len(vals) - 1), H - 8 - (v - lo) / span * (H - 24)) for k, v in enumerate(vals)]
    linha = _suave(pts)
    return (f"<svg viewBox='0 0 {W} {H}' preserveAspectRatio='none'><defs><linearGradient id='{gid}' x1='0' y1='0' x2='0' y2='1'>"
            f"<stop offset='0' stop-color='{cor}' stop-opacity='.35'/><stop offset='1' stop-color='{cor}' stop-opacity='0'/>"
            f"</linearGradient></defs><path d='{linha} L{W},{H} L0,{H} Z' fill='url(#{gid})'/>"
            f"<path d='{linha}' fill='none' stroke='{cor}' stroke-width='2.5' stroke-linecap='round' vector-effect='non-scaling-stroke'/></svg>")


def _pct(atual, anterior):
    if anterior in (None, 0) or atual is None:
        return None
    return (atual / anterior - 1) * 100


def _delta_html(p):
    if p is None:
        return "<div class='kp-d neu'>sem mês anterior para comparar</div>"
    seta = "↗" if p >= 0 else "↘"
    txt = f"{p:+.1f}%".replace(".", ",")
    return (f"<div class='kp-d {'neg' if p < 0 else ''}'>{seta} {txt}</div>"
            f"<div class='kp-n'>em relação ao mês anterior</div>")


def _kpi(titulo, valor, icone, p, spark, escuro=False, nota=""):
    cor_ic = "#FFFFFF" if escuro else "#1374E9"
    rodape = _delta_html(p) if p is not None or not nota else f"<div class='kp-n'>{nota}</div>"
    if nota and p is None:
        rodape = f"<div class='kp-d neu'>{nota}</div>"
    return (f"<div class='kp{' escuro' if escuro else ''}'><span class='kp-ic'>{_ic(icone, cor_ic)}</span>"
            f"<div class='kp-c'><div class='kp-t'>{html.escape(titulo)}</div><div class='kp-v'>{valor}</div>{rodape}</div>"
            f"<div class='kp-sp'>{spark}</div></div>")


def _bonito(v):
    """Passo 'redondo' para o eixo do gráfico (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8 x 10^k)."""
    import math
    if v <= 0:
        return 1.0
    e = 10 ** math.floor(math.log10(v))
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if v <= m * e:
            return m * e
    return 10 * e


def _eixo_rot(v):
    return "0" if v == 0 else (f"{v / 1000:g} mil" if v >= 1000 else f"{v:g}")


def _grafico_linha(rotulos, valores, ultimo_rot):
    """Evolução das compras: curva suave com área, pontos e destaque do último valor (SVG)."""
    W, H, ml, mr, mt, mb = 820, 290, 64, 26, 44, 36
    n = len(valores)
    passo = _bonito((max(valores) * 1.05 or 1) / 4)
    topo = passo * 4
    px = lambda k: ml + (k * (W - ml - mr) / (n - 1) if n > 1 else (W - ml - mr) / 2)
    py = lambda v: H - mb - v / topo * (H - mt - mb)
    g = []
    for t in range(5):
        y = py(t * passo)
        g.append(f"<line x1='{ml}' y1='{y:.1f}' x2='{W - mr}' y2='{y:.1f}' stroke='#E6ECF6'/>"
                 f"<text x='{ml - 10}' y='{y + 4:.1f}' text-anchor='end' font-size='12' fill='#5A6B85'>{_eixo_rot(t * passo)}</text>")
    for k, r in enumerate(rotulos):
        g.append(f"<line x1='{px(k):.1f}' y1='{mt - 14}' x2='{px(k):.1f}' y2='{H - mb}' stroke='#EEF2F9'/>"
                 f"<text x='{px(k):.1f}' y='{H - 10}' text-anchor='middle' font-size='12' fill='#5A6B85'>{html.escape(r)}</text>")
    pts = [(px(k), py(v)) for k, v in enumerate(valores)]
    if n > 1:
        linha = _suave(pts)
        g.append("<defs><linearGradient id='lnA' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#1374E9' stop-opacity='.30'/>"
                 "<stop offset='1' stop-color='#1374E9' stop-opacity='0'/></linearGradient></defs>")
        g.append(f"<path d='{linha} L{pts[-1][0]:.1f},{H - mb} L{pts[0][0]:.1f},{H - mb} Z' fill='url(#lnA)'/>")
        g.append(f"<path d='{linha}' fill='none' stroke='#1374E9' stroke-width='3.5' stroke-linecap='round'/>")
    for x, y in pts:
        g.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='5.5' fill='#fff' stroke='#1374E9' stroke-width='3'/>")
    x, y = pts[-1]
    bw = 112
    bx = min(max(x - bw / 2, ml), W - mr - bw + 6)
    g.append(f"<rect x='{bx:.1f}' y='{max(4, y - 44):.1f}' width='{bw}' height='28' rx='8' fill='#fff' stroke='#DCE5F3'/>"
             f"<text x='{bx + bw / 2:.1f}' y='{max(4, y - 44) + 19:.1f}' text-anchor='middle' font-size='13' font-weight='700' "
             f"fill='#0A1F44'>{html.escape(ultimo_rot)}</text>")
    return f"<svg class='ln-svg' viewBox='0 0 {W} {H}' font-family='Manrope,Inter,sans-serif'>{''.join(g)}</svg>"


_CORES_CAT = ["#1374E9", "#3FA9F5", "#FFC700", "#D5DAE3"]


def _rosca(cats, total, rot_mes):
    """Compras por categoria: rosca em SVG + legenda com porcentagem."""
    r, sw = 78, 30
    circ = []
    cum = 0.0
    for (nome, v), cor in zip(cats, _CORES_CAT):
        p = v / total * 100 if total else 0
        circ.append(f"<circle cx='105' cy='105' r='{r}' fill='none' stroke='{cor}' stroke-width='{sw}' pathLength='100' "
                    f"stroke-dasharray='{max(p - .6, 0):.2f} {100 - max(p - .6, 0):.2f}' stroke-dashoffset='{-cum:.2f}' "
                    f"transform='rotate(-90 105 105)'/>")
        cum += p
    centro = (f"<text x='105' y='92' text-anchor='middle' font-size='10.5' fill='#5A6B85'>Total de Compras</text>"
              f"<text x='105' y='113' text-anchor='middle' font-size='16' font-weight='800' fill='#0A1F44'>{html.escape(ui.moeda(total))}</text>"
              f"<text x='105' y='132' text-anchor='middle' font-size='10.5' fill='#5A6B85'>{html.escape(rot_mes)}</text>")
    leg = "".join(
        f"<div class='dn-li'><i style='background:{cor}'></i><span>{html.escape(str(nome))}</span>"
        f"<b>{(v / total * 100 if total else 0):.0f}%</b></div>" for (nome, v), cor in zip(cats, _CORES_CAT))
    return (f"<div class='dn-wrap'><svg viewBox='0 0 210 210' font-family='Manrope,Inter,sans-serif'>"
            f"<circle cx='105' cy='105' r='{r}' fill='none' stroke='#EEF2F9' stroke-width='{sw}'/>{''.join(circ)}{centro}</svg>"
            f"<div class='dn-leg'>{leg}</div></div>")


def _cab(icone, titulo, sub=""):
    s = f"<div class='bx-s'>{html.escape(sub)}</div>" if sub else ""
    return (f"<div class='bx-h'><span class='bx-ic'>{_ic(icone)}</span><div><div class='bx-t'>{html.escape(titulo)}</div>{s}</div></div>")


def _qry(sql, params):
    try:
        return db.query(sql, params)
    except Exception:
        return pd.DataFrame()


def _qtd_alerta(unidade_id):
    filtro = "" if unidade_id is None else "and v.unidade_id = :u"
    try:
        r = db.query_one(
            f"""select count(*) as n from vw_estoque_unidade v
                join produtos p on p.id = v.produto_id and p.ativo
                where (v.saldo <= 0 or (p.estoque_minimo > 0 and v.saldo <= p.estoque_minimo)) {filtro}""",
            {"u": unidade_id})
        return int(r["n"])
    except Exception:
        return None


def _alerta_pedido_corpo():
    """Cartão 'Alerta de Pedido': pedidos de gerentes aguardando decisão. Atualiza sozinho (30 s)."""
    pend = _pendencias()
    caixa = ui.logo_base64("caixa_alerta.png")
    try:
        alerta = st.container(key="alerta_ped")
    except TypeError:
        alerta, caixa = st.container(border=True), ""
    with alerta:
        _md(f"<div style='display:flex;align-items:center;gap:.7rem'><span class='bx-ic' style='background:#fff'>{_ic('sino')}</span>"
            f"<span class='al-tt'>Alerta de Pedido</span></div>", unsafe_allow_html=True)
        if pend is None:
            _md("<div class='al-tx'>Os pedidos dos gerentes aparecem aqui para Compras e gestor.</div>", unsafe_allow_html=True)
        else:
            ped, novos = pend
            ant = st.session_state.get("_ult_pedidos")
            if ant is not None and ped > ant:
                try:
                    st.toast(f"Novo pedido recebido! ({ped} aguardando)", icon="🛒")
                except Exception:
                    pass
            st.session_state["_ult_pedidos"] = ped
            if ped == 0 and novos == 0:
                texto = "Nenhum pedido aguardando decisão."
            else:
                partes = []
                if ped:
                    partes.append(f"{ped} {'pedido aguarda' if ped == 1 else 'pedidos aguardam'} decisão")
                if novos:
                    partes.append(f"{novos} {'item novo sugerido' if novos == 1 else 'itens novos sugeridos'}")
                texto = " e ".join(partes) + "."
            _md(f"<div class='al-tx'>{html.escape(texto)}</div>", unsafe_allow_html=True)
            if ped:
                ult = _qry("""select s.id, l.nome as unidade, s.criado_em from solicitacoes s
                              join locais l on l.id = s.local_id where s.status = 'pendente'
                              order by s.criado_em desc limit 1""", {})
                if not ult.empty:
                    r = ult.iloc[0]
                    quando = pd.to_datetime(r["criado_em"], utc=True).tz_convert("America/Sao_Paulo").strftime("%d/%m %H:%M")
                    _md(f"<div class='bx-s' style='margin:-.5rem 0 .9rem 0'>Último: nº {int(r['id'])} · "
                        f"{html.escape(str(r['unidade']))} · {quando}</div>", unsafe_allow_html=True)
        pg = st.session_state.get("_pg_pedidos")
        if pg is not None and pend is not None:
            try:
                st.page_link(pg, label="Ver pedidos", icon=":material/arrow_forward:")
            except Exception:
                pass
        if caixa:
            _md(f"<img class='al-box' src='data:image/png;base64,{caixa}'/>", unsafe_allow_html=True)


try:
    _alerta_pedido = st.fragment(run_every="30s")(_alerta_pedido_corpo)
except Exception:                       # Streamlit sem fragmento: o cartão atualiza a cada interação
    _alerta_pedido = _alerta_pedido_corpo


def _janela(meses, mes, n):
    """Os n últimos meses até o escolhido (n=0: todos)."""
    ate = [m for m in meses if m <= mes]
    return ate[-n:] if n else ate


def _aba_resumo(unidade_id, unidade_nome, filtro_nf, params, nf, mes, anterior):
    pend = _pendencias()
    n_conf = int(nf["conferir"].sum()) if nf is not None and not nf.empty else 0
    if pend and pend[0]:
        ui.aviso(f"<b>{pend[0]}</b> pedido(s) de gerentes aguardando decisão de Compras.", "alerta")
    if pend and pend[1]:
        ui.aviso(f"<b>{pend[1]}</b> item(ns) novo(s) sugerido(s) pelos gerentes aguardando cadastro.", "alerta")
    if n_conf:
        ui.aviso(f"<b>{n_conf}</b> NF(s) de {_rot(mes)} marcada(s) para conferir.", "alerta")

    if nf is None:
        st.info("Nenhuma NF lançada ainda.")
        return

    ser = _qry(f"""select to_char(n.data_emissao, 'YYYY-MM') as mes, sum(n.valor_total)::float as valor,
                          count(*) as nfs, count(distinct n.unidade_id) as unidades
                   from nfe n where 1=1 {filtro_nf} group by 1 order by 1""", params)
    ite = _qry(f"""select to_char(n.data_emissao, 'YYYY-MM') as mes, count(*) as itens
                   from nfe_itens i join nfe n on n.id = i.nfe_id where 1=1 {filtro_nf} group by 1""", params)
    meses = ser["mes"].tolist()
    if mes not in meses:
        st.info("Sem dados para o mês escolhido.")
        return
    d_val = dict(zip(ser["mes"], ser["valor"]))
    d_nfs = dict(zip(ser["mes"], ser["nfs"]))
    d_un = dict(zip(ser["mes"], ser["unidades"]))
    d_it = dict(zip(ite["mes"], ite["itens"])) if not ite.empty else {}
    jan6 = _janela(meses, mes, 6)
    ant = meses[meses.index(mes) - 1] if meses.index(mes) > 0 else None
    sp = lambda d: [float(d.get(m, 0)) for m in jan6]
    pc = lambda d: _pct(d.get(mes, 0), d.get(ant) if ant else None)

    a, b, c, d = st.columns(4)
    with a:
        _md(_kpi("Valor total em compras", ui.moeda(d_val.get(mes, 0)), "carrinho", pc(d_val),
                         _spark(sp(d_val), "#2F8BFF"), escuro=True), unsafe_allow_html=True)
    with b:
        _md(_kpi("Itens comprados", f"{int(d_it.get(mes, 0)):,}".replace(",", "."), "caixa", pc(d_it),
                         _spark(sp(d_it), "#1374E9"), nota="itens das NFs lançadas"), unsafe_allow_html=True)
    with c:
        _md(_kpi("Notas fiscais", f"{int(d_nfs.get(mes, 0)):,}".replace(",", "."), "nota", pc(d_nfs),
                         _spark(sp(d_nfs), "#7B61FF")), unsafe_allow_html=True)
    with d:
        _md(_kpi("Unidades ativas", f"{int(d_un.get(mes, 0)):02d}", "predio", pc(d_un),
                         _spark(sp(d_un), "#25B56A", barras=True), nota="com compras no mês"), unsafe_allow_html=True)

    # --- evolução (linha) + compras por categoria (rosca) ---
    g1, g2 = st.columns([3, 2])
    with g1, st.container(border=True):
        h1, h2 = st.columns([3, 2])
        with h1:
            _md(_cab("carrinho", "Evolução das compras", "Acompanhe o investimento ao longo do tempo"),
                        unsafe_allow_html=True)
        with h2:
            ops = ["6 meses", "12 meses", "Ano todo"]
            try:
                per = st.segmented_control("Período", ops, default="6 meses", key="dash_per", label_visibility="collapsed")
            except Exception:
                per = st.radio("Período", ops, horizontal=True, key="dash_per", label_visibility="collapsed")
        n = {"6 meses": 6, "12 meses": 12}.get(per or "6 meses", 0)
        jn = _janela(meses, mes, n)
        rots = [(MESES[int(m[5:])] + ("" if len(jn) <= 6 else "/" + m[2:4])) for m in jn]
        _md(_grafico_linha(rots, [float(d_val[m]) for m in jn], ui.moeda(d_val[jn[-1]])), unsafe_allow_html=True)

    cat = _qry(f"""select coalesce(c.nome, 'Sem categoria') as categoria, sum(i.valor_total)::float as valor
                   from nfe_itens i join nfe n on n.id = i.nfe_id
                   left join produtos p on p.id = i.produto_id left join categorias c on c.id = p.categoria_id
                   where to_char(n.data_emissao, 'YYYY-MM') = :m {filtro_nf}
                   group by 1 order by 2 desc""", {**params, "m": mes})
    with g2, st.container(border=True):
        _md(_cab("rosca", "Compras por categoria", "Distribuição do investimento"), unsafe_allow_html=True)
        cat = cat[cat["valor"] > 0] if not cat.empty else cat
        if cat.empty:
            st.caption("Sem itens de NF carregados neste mês para dividir por categoria.")
        else:
            lista = list(zip(cat["categoria"], cat["valor"]))
            top, resto = lista[:3], lista[3:]
            if resto:
                top.append(("Outros", sum(v for _, v in resto)))
            elif len(top) == 3 and len(lista) == 3:
                pass
            _md(_rosca(top, float(cat["valor"].sum()), _rot(mes)), unsafe_allow_html=True)

    # --- top produtos, alerta de estoque, resumo por unidade ---
    h1, h2, h3 = st.columns(3)
    top = _qry(f"""select coalesce(p.nome, i.descricao) as produto, sum(i.valor_total)::float as valor
                   from nfe_itens i join nfe n on n.id = i.nfe_id left join produtos p on p.id = i.produto_id
                   where to_char(n.data_emissao, 'YYYY-MM') = :m {filtro_nf}
                   group by 1 order by 2 desc limit 5""", {**params, "m": mes})
    with h1, st.container(border=True):
        _md(_cab("troféu", "Top 5 produtos mais comprados", f"Valor em {_rot(mes)}"), unsafe_allow_html=True)
        if top.empty:
            st.caption("Sem itens de NF carregados neste mês.")
        else:
            mx = float(top["valor"].max()) or 1.0
            _md("".join(
                f"<div class='tp-i'><span class='tp-n'>{k}</span><span class='tp-nm'>{html.escape(str(r.produto))}</span>"
                f"<div class='tp-b'><div style='width:{max(4, r.valor / mx * 100):.0f}%'></div></div>"
                f"<span class='tp-v'>{html.escape(ui.moeda(r.valor))}</span></div>"
                for k, r in enumerate(top.itertuples(), 1)), unsafe_allow_html=True)

    with h2:
        _alerta_pedido()

    por_un = (nf.groupby("unidade")["valor"].sum().sort_values(ascending=False).head(6))
    with h3, st.container(border=True):
        _md(_cab("barras", "Resumo por Unidade", f"Compras de {_rot(mes)}"), unsafe_allow_html=True)
        if por_un.empty:
            st.caption("Sem compras no mês.")
        else:
            mx = float(por_un.max()) or 1.0
            _md("".join(
                f"<div class='un-i'><span>{html.escape(str(u))}</span><div class='un-b'><div style='width:{max(4, v / mx * 100):.0f}%'></div></div>"
                f"<b>{html.escape(ui.moeda(v))}</b></div>" for u, v in por_un.items()), unsafe_allow_html=True)


def _aba_compras(nf, mes):
    if nf is None or nf.empty:
        st.info("Nenhuma NF no período.")
        return
    prod = nf.loc[nf["tipo"] == "produto", "valor"].sum()
    serv = nf.loc[nf["tipo"] == "servico", "valor"].sum()
    a, b, c = st.columns(3)
    with a:
        ui.card("Valor total", ui.moeda(nf["valor"].sum()), f"{len(nf)} NF(s) em {_rot(mes)}")
    with b:
        ui.card("Produtos", ui.moeda(prod), "mercadorias e materiais")
    with c:
        ui.card("Serviços", ui.moeda(serv), "contratos e prestadores")
    g1, g2 = st.columns(2)
    with g1, st.container(border=True):
        st.caption("Gastos por unidade")
        ui.grafico_barras(nf.groupby("unidade", as_index=False)["valor"].sum(), "unidade", "valor", ui.AZUL, topo=None)
    with g2, st.container(border=True):
        st.caption("Maiores fornecedores (top 10)")
        ui.grafico_barras(nf.groupby("fornecedor", as_index=False)["valor"].sum(), "fornecedor", "valor", ui.AMARELO)


def _aba_estoque(unidade_id):
    try:
        unidades = db.query(estoque.SQL_UNIDADES)
    except Exception:
        st.info("O controle de estoque ainda não está disponível neste ambiente.")
        return
    if unidade_id is not None:
        unidades = unidades[unidades["id"] == unidade_id]
    if unidades.empty:
        st.info("A unidade selecionada não retira material da Central. Escolha 'Todas as unidades' "
                "ou uma das unidades atendidas pela Central.")
        return
    nomes = unidades["nome"].tolist()
    escolha = nomes[0]
    if len(nomes) > 1:
        escolha = st.segmented_control("Unidade atendida pela Central", nomes, default=nomes[0],
                                       key="dash_est_un") or nomes[0]
    uid = int(unidades.loc[unidades["nome"] == escolha, "id"].iloc[0])
    try:
        df = db.query(estoque.SQL_SALDO, {"u": uid})
    except Exception:
        st.info("Ainda não há dados de estoque para esta unidade.")
        return
    if df.empty:
        st.info("Nenhum item no estoque ainda. Faça a contagem inicial na tela Estoque.")
        return
    falta = df[df["saldo"] <= 0]
    baixo = df[(df["saldo"] > 0) & (df["minimo"] > 0) & (df["saldo"] <= df["minimo"])]
    reserv = df[df["reservado"] > 0]
    a, b, c, d = st.columns(4)
    with a:
        ui.card("Itens controlados", len(df), escolha)
    with b:
        ui.card("Em falta", len(falta), "saldo zerado ou negativo", "perigo" if len(falta) else "ok")
    with c:
        ui.card("Abaixo do mínimo", len(baixo), "só itens com mínimo definido", "alerta" if len(baixo) else "ok")
    with d:
        ui.card("Com pedido reservado", len(reserv), "aguardando retirada", "alerta" if len(reserv) else "")

    atencao = df[(df["saldo"] <= 0) | ((df["minimo"] > 0) & (df["saldo"] <= df["minimo"]))]
    st.subheader("Itens que precisam de atenção")
    if atencao.empty:
        ui.aviso("Nenhum item em falta ou abaixo do mínimo.", "ok")
    else:
        st.dataframe(
            atencao[["nome", "categoria", "unidade", "saldo", "reservado", "disponivel", "minimo"]]
            .sort_values("saldo"), hide_index=True, width="stretch",
            column_config={
                "nome": "Produto", "categoria": "Categoria", "unidade": "Un.",
                "saldo": st.column_config.NumberColumn("Saldo", format="%.2f"),
                "reservado": st.column_config.NumberColumn("Reservado", format="%.2f"),
                "disponivel": st.column_config.NumberColumn("Disponível", format="%.2f"),
                "minimo": st.column_config.NumberColumn("Mínimo", format="%.2f"),
            })
    st.caption("Veja o detalhe completo, faça contagens e ajustes na tela **Estoque**.")


def _aba_categorias(unidade_id, unidade_nome):
    st.caption("Clique numa barra para abrir os itens comprados daquela categoria.")
    g1, g2 = st.columns(2)
    prod_cat = db.query(
        """select coalesce(c.nome, 'Sem categoria') as categoria, count(*) as produtos
           from produtos p left join categorias c on c.id = p.categoria_id
           where p.ativo group by 1 order by 2 desc"""
    )
    forn_cat = db.query(
        """select c.nome as categoria, count(*) as fornecedores
           from fornecedor_categorias fc
           join categorias c on c.id = fc.categoria_id
           join fornecedores f on f.id = fc.fornecedor_id and f.ativo
           group by 1 order by 2 desc"""
    )
    clique = None
    with g1, st.container(border=True):
        st.caption("Produtos por categoria")
        if prod_cat.empty:
            st.info("Nenhum produto cadastrado ainda.")
        else:
            clique = _grafico_clicavel(prod_cat, "produtos", ui.AZUL, "ch_prod_cat") or clique
    with g2, st.container(border=True):
        st.caption("Fornecedores por categoria")
        if forn_cat.empty:
            st.info("Nenhum fornecedor cadastrado ainda.")
        else:
            clique = _grafico_clicavel(forn_cat, "fornecedores", ui.AMARELO, "ch_forn_cat") or clique

    _area_itens_por_categoria(unidade_id, unidade_nome, clique,
                              sorted(set(prod_cat["categoria"]) | set(forn_cat["categoria"])))


def _grafico_clicavel(df, campo: str, cor: str, key: str):
    """Barras horizontais clicáveis. Devolve a categoria clicada (ou None)."""
    import altair as alt
    sel = alt.selection_point(fields=["categoria"], name="sel")
    ch = (alt.Chart(df)
          .mark_bar(color=cor, cursor="pointer")
          .encode(y=alt.Y("categoria:N", sort="-x", title=None),
                  x=alt.X(f"{campo}:Q", title=campo),
                  opacity=alt.condition(sel, alt.value(1.0), alt.value(0.45)),
                  tooltip=["categoria", campo])
          .add_params(sel)
          .properties(height=max(160, 34 * len(df))))
    ev = st.altair_chart(ch, on_select="rerun", key=key)
    try:
        selecao = ev.selection.get("sel") if hasattr(ev.selection, "get") else ev["selection"]["sel"]
    except Exception:
        return None
    if isinstance(selecao, list) and selecao:
        return selecao[0].get("categoria")
    if isinstance(selecao, dict):
        v = selecao.get("categoria")
        return v[0] if isinstance(v, list) and v else v
    return None


def _area_itens_por_categoria(unidade_id, unidade_nome, clique, categorias):
    """Área abaixo dos gráficos: itens comprados, valores e fornecedores da categoria."""
    st.subheader("Itens comprados por categoria")
    # o clique na barra preenche a categoria escolhida
    if clique and clique != st.session_state.get("_dash_ultimo_clique"):
        st.session_state["dash_cat_sel"] = clique
        st.session_state["_dash_ultimo_clique"] = clique

    filtro = "" if unidade_id is None else "and n.unidade_id = :u"
    df = db.query(
        f"""select coalesce(c.nome, 'Sem categoria') as categoria,
                   coalesce(p.nome, i.descricao) as produto, p.codigo,
                   coalesce(nullif(f.nome_fantasia, ''), f.razao_social) as fornecedor,
                   l.nome as unidade, n.numero as nf, n.data_emissao,
                   to_char(n.data_emissao, 'YYYY-MM') as mes, i.unidade_nf,
                   i.quantidade::float as quantidade, i.valor_total::float as valor
            from nfe_itens i
            join nfe n on n.id = i.nfe_id
            join locais l on l.id = n.unidade_id
            join fornecedores f on f.id = n.fornecedor_id
            left join produtos p on p.id = i.produto_id
            left join categorias c on c.id = p.categoria_id
            where 1=1 {filtro}""",
        {"u": unidade_id})
    if df.empty:
        st.info("Nenhum item de NF carregado ainda.")
        return

    nomes_mes = ["", "Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
    rot = lambda m: f"{nomes_mes[int(m[5:])]}/{m[:4]}"
    f1, f2 = st.columns([2, 3])
    with f1:
        opcoes = ["Todas as categorias"] + [c for c in categorias if c in set(df["categoria"])]
        if st.session_state.get("dash_cat_sel") not in opcoes:
            st.session_state["dash_cat_sel"] = "Todas as categorias"
        cat = st.selectbox("Categoria", opcoes, key="dash_cat_sel")
    with f2:
        meses = sorted(df["mes"].unique(), reverse=True)
        sel_m = st.multiselect("Período (mês de emissão)", meses, format_func=rot,
                               key="dash_cat_meses", placeholder="Todos os meses")
    vis = df if not sel_m else df[df["mes"].isin(sel_m)]
    if cat != "Todas as categorias":
        vis = vis[vis["categoria"] == cat]
    if vis.empty:
        st.info("Nenhum item comprado nesse filtro.")
        return

    periodo = ", ".join(rot(m) for m in sorted(sel_m)) if sel_m else "todos os meses"
    st.caption(f"{cat} · {unidade_nome} · {periodo}")
    a, b, c = st.columns(3)
    with a:
        ui.card("Valor dos itens", ui.moeda(vis["valor"].sum()))
    with b:
        ui.card("Produtos diferentes", vis["produto"].nunique())
    with c:
        ui.card("Fornecedores", vis["fornecedor"].nunique())

    if cat == "Todas as categorias":
        st.caption("Valor comprado por categoria e fornecedor — escolha uma categoria (ou clique "
                   "numa barra acima) para abrir os itens.")
        piv = vis.pivot_table(index="categoria", columns="fornecedor", values="valor",
                              aggfunc="sum", fill_value=0)
        piv["Total"] = piv.sum(axis=1)
        st.dataframe(piv.sort_values("Total", ascending=False).map(ui.moeda), width="stretch")
        return

    # uma "pasta" por fornecedor, com os itens comprados dentro
    por_forn = vis.groupby("fornecedor")["valor"].sum().sort_values(ascending=False)
    for forn, total_f in por_forn.items():
        itf = vis[vis["fornecedor"] == forn].sort_values("data_emissao")
        res = (itf.groupby(["produto", "unidade_nf"], as_index=False)
                  .agg(quantidade=("quantidade", "sum"), valor=("valor", "sum"),
                       nfs=("nf", "nunique"),
                       unidades=("unidade", lambda x: ", ".join(sorted(set(x)))),
                       ultima=("data_emissao", "max")))
        res["preco_medio"] = res["valor"] / res["quantidade"]
        ult = itf.groupby("produto").tail(1).set_index("produto")
        res["ultimo_preco"] = res["produto"].map(ult["valor"] / ult["quantidade"])
        res = res.sort_values("valor", ascending=False)
        with st.expander(f":material/folder: {forn} — {ui.moeda(total_f)} · {len(res)} produto(s)"):
            st.dataframe(
                res[["produto", "unidade_nf", "quantidade", "valor", "preco_medio", "ultimo_preco",
                     "nfs", "unidades", "ultima"]],
                hide_index=True, width="stretch",
                column_config={
                    "produto": "Produto", "unidade_nf": "Un.",
                    "quantidade": st.column_config.NumberColumn("Qtd", format="%.2f"),
                    "valor": st.column_config.NumberColumn("Valor", format="R$ %.2f"),
                    "preco_medio": st.column_config.NumberColumn("Preço médio", format="R$ %.2f"),
                    "ultimo_preco": st.column_config.NumberColumn("Último preço", format="R$ %.2f"),
                    "nfs": "NFs", "unidades": "Unidades que compraram",
                    "ultima": st.column_config.DateColumn("Última compra", format="DD/MM/YYYY"),
                })
