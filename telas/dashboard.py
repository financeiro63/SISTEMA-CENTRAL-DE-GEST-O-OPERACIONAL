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
.dash-banner{background-color:#021432;display:flex;justify-content:space-between;align-items:center;gap:1rem;color:#fff;border-radius:18px;min-height:128px;padding:1.2rem 1.8rem;margin:0 0 1rem 0;box-shadow:0 2px 10px rgba(10,37,64,.12);border-bottom:4px solid #FFD90A;}
.dash-ola{font-size:1.65rem;font-weight:800;line-height:1.15;color:#fff;}
.dash-sub{font-size:.95rem;color:#C9D8F2;margin-top:.3rem;}
.dash-data{font-size:.85rem;font-weight:600;color:#0A2540;background:#fff;border:0;box-shadow:0 2px 8px rgba(0,0,0,.18);border-radius:999px;padding:.4rem .9rem;white-space:nowrap;}
.card.escuro{background:#021432 !important;border-color:#021432 !important;}
.card.escuro .rotulo,.card.escuro .nota{color:#B9C7E0 !important;}
.card.escuro .valor{color:#fff !important;}
.rk-item{margin:.55rem 0;}
.rk-topo{display:flex;justify-content:space-between;gap:.6rem;font-size:.88rem;color:#16233A;}
.rk-topo b{font-weight:700;}
.rk-barra{height:7px;background:#E8EEF8;border-radius:99px;margin-top:.3rem;overflow:hidden;}
.rk-barra>div{height:100%;background:#1374E9;border-radius:99px;}
.al-item{display:flex;justify-content:space-between;gap:.6rem;align-items:center;font-size:.88rem;padding:.45rem 0;border-bottom:1px solid #EEF2F9;color:#16233A;}
.al-item:last-child{border-bottom:0;}
.al-tag{font-size:.72rem;font-weight:700;border-radius:99px;padding:.15rem .55rem;white-space:nowrap;}
.al-tag.falta{background:#FDE7E5;color:#C8372D;}
.al-tag.baixo{background:#FFF3D1;color:#8A6500;}
</style>"""


def _rot(m: str) -> str:
    return f"{MESES[int(m[5:])]}/{m[:4]}"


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
    fundo = ("linear-gradient(90deg,#021432 0%,#021432 34%,rgba(2,20,50,.55) 56%,rgba(2,20,50,0) 80%),"
             f"url(data:image/jpeg;base64,{foto}) right center/auto 100% no-repeat,#021432") if foto else \
            "linear-gradient(110deg,#021432 0%,#0B2E66 55%,#1374E9 120%)"
    st.markdown(
        f"<div class='dash-banner' style=\"background:{fundo}\"><div class='dash-banner-txt'>"
        f"<div class='dash-ola'>{_saudacao()}{', ' + nome if nome else ''}!</div>"
        f"<div class='dash-sub'>Visão geral de compras, estoque e pedidos da Manta.</div></div>"
        f"<div class='dash-data'>{_hoje()}</div></div>",
        unsafe_allow_html=True)


def render():
    st.markdown(_CSS_DASH, unsafe_allow_html=True)
    _banner()

    f1, f2, _ = st.columns([2, 2, 3])
    with f1:
        unidade_id, unidade_nome = ui.filtro_unidade("dash_unidade")
    filtro_nf = "" if unidade_id is None else "and n.unidade_id = :u"
    params = {"u": unidade_id}

    meses = db.query(f"""select distinct to_char(data_emissao, 'YYYY-MM') as mes
                         from nfe n where 1=1 {filtro_nf} order by 1 desc""", params)["mes"].tolist()
    mes = None
    with f2:
        if meses:
            mes = st.selectbox("Mês de emissão", meses, format_func=_rot, key="dash_mes")

    aba_res, aba_comp, aba_est, aba_cat = st.tabs(["Resumo", "Compras", "Estoque", "Categorias"])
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
def _top_fornecedores(nf, n=5):
    t = nf.groupby("fornecedor")["valor"].sum().sort_values(ascending=False).head(n)
    if t.empty:
        st.caption("Sem compras no mês.")
        return
    mx = float(t.max()) or 1.0
    linhas = "".join(
        f"<div class='rk-item'><div class='rk-topo'><span>{html.escape(str(f))}</span><b>{ui.moeda(v)}</b></div>"
        f"<div class='rk-barra'><div style='width:{max(3, v / mx * 100):.0f}%'></div></div></div>"
        for f, v in t.items())
    st.markdown(linhas, unsafe_allow_html=True)


def _alerta_estoque(unidade_id):
    """Até 5 itens da Central em falta ou abaixo do mínimo. None se o módulo de estoque não existir."""
    filtro = "" if unidade_id is None else "and v.unidade_id = :u"
    try:
        return db.query(
            f"""select p.nome, v.saldo::float as saldo, coalesce(p.estoque_minimo, 0)::float as minimo,
                       l.nome as unidade
                from vw_estoque_unidade v
                join produtos p on p.id = v.produto_id and p.ativo
                join locais l on l.id = v.unidade_id
                where (v.saldo <= 0 or (p.estoque_minimo > 0 and v.saldo <= p.estoque_minimo)) {filtro}
                order by v.saldo asc, p.nome limit 5""", {"u": unidade_id})
    except Exception:
        return None


def _donut_tipo(nf):
    t = nf.assign(Tipo=nf["tipo"].map(ROTULO_TIPO).fillna(nf["tipo"])).groupby("Tipo", as_index=False)["valor"].sum()
    t = t[t["valor"] > 0]
    if t.empty:
        st.caption("Sem compras no mês.")
        return
    try:
        import altair as alt
        t = t.assign(_fmt=t["valor"].map(ui.moeda))
        ch = (alt.Chart(t).mark_arc(innerRadius=62, outerRadius=100)
              .encode(theta=alt.Theta("valor:Q"),
                      color=alt.Color("Tipo:N", scale=alt.Scale(domain=["Produtos", "Serviços"],
                                                                range=["#1374E9", "#FFD90A"]),
                                      legend=alt.Legend(orient="bottom", title=None)),
                      tooltip=[alt.Tooltip("Tipo:N"), alt.Tooltip("_fmt:N", title="Valor")])
              .properties(height=240).configure_view(stroke=None))
        st.altair_chart(ch, theme=None)
    except Exception:
        st.dataframe(t[["Tipo", "valor"]], hide_index=True)


def _aba_resumo(unidade_id, unidade_nome, filtro_nf, params, nf, mes, anterior):
    pend = _pendencias()
    est = _resumo_estoque(unidade_id)

    # faixas de atenção: só aparecem quando há algo a decidir
    n_conf = int(nf["conferir"].sum()) if nf is not None and not nf.empty else 0
    if pend and pend[0]:
        ui.aviso(f"<b>{pend[0]}</b> pedido(s) de gerentes aguardando decisão de Compras.", "alerta")
    if pend and pend[1]:
        ui.aviso(f"<b>{pend[1]}</b> item(ns) novo(s) sugerido(s) pelos gerentes aguardando cadastro.", "alerta")
    if n_conf:
        ui.aviso(f"<b>{n_conf}</b> NF(s) de {_rot(mes)} marcada(s) para conferir.", "alerta")
    if est and est[1]:
        ui.aviso(f"<b>{est[1]}</b> item(ns) da Central com saldo zerado ou negativo.", "perigo")
    if not (n_conf or (pend and (pend[0] or pend[1])) or (est and est[1])):
        ui.aviso("Nada pendente no momento.", "ok")

    if nf is None:
        st.info("Nenhuma NF lançada ainda.")
        return

    # --- indicadores ---
    total = nf["valor"].sum()
    nota, tend = "valor das NFs lançadas", ""
    ant_mes, ant_val = anterior if anterior else (None, None)
    if ant_val:
        pct = (total / ant_val - 1) * 100
        nota, tend = f"{pct:+.0f}% vs {_rot(ant_mes)}", ("down" if pct > 0 else "up")  # gasto maior = atenção
    a, b, c, d = st.columns(4)
    with a:
        ui.card(f"Compras em {_rot(mes)}", ui.moeda(total), nota, "escuro", tendencia=tend)
    with b:
        ui.card("NFs lançadas", len(nf), f"produtos {ui.moeda(nf.loc[nf['tipo'] == 'produto', 'valor'].sum())}")
    with c:
        ui.card("NFs a conferir", n_conf, "divergências a revisar", "alerta" if n_conf else "ok")
    with d:
        if pend is not None:
            ui.card("Pedidos pendentes", pend[0], f"{pend[1]} item(ns) novo(s)", "alerta" if pend[0] else "ok")
        else:
            ui.card("Unidades ativas", db.query_one(
                "select count(*) as n from locais where ativo and tipo = 'unidade'")["n"])

    # --- evolução + rosca ---
    g1, g2 = st.columns([3, 2])
    ev = db.query(
        f"""select to_char(data_emissao, 'YYYY-MM') as mes, n.tipo, sum(valor_total)::float as valor
            from nfe n where 1=1 {filtro_nf} group by 1, 2 order by 1 desc limit 24""", params)
    with g1, st.container(border=True):
        st.markdown("**Evolução das compras**")
        st.caption("Valor lançado por mês de emissão (últimos 6 meses)")
        if ev.empty:
            st.info("Sem dados para o gráfico.")
        else:
            ultimos = sorted(ev["mes"].unique())[-6:]
            ev = ev[ev["mes"].isin(ultimos)].copy()
            ev["rotulo"] = ev["mes"].map(_rot)
            ev["Tipo"] = ev["tipo"].map(ROTULO_TIPO).fillna(ev["tipo"])
            ui.grafico_mensal(ev, "mes", "rotulo", "valor", "Tipo", {"Produtos": "#1374E9", "Serviços": "#FFD90A"})
    with g2, st.container(border=True):
        st.markdown("**Produtos x Serviços**")
        st.caption(f"Compras de {_rot(mes)}")
        _donut_tipo(nf)

    # --- top fornecedores, alerta de estoque, resumo por unidade ---
    h1, h2, h3 = st.columns(3)
    with h1, st.container(border=True):
        st.markdown("**Top 5 fornecedores**")
        st.caption(f"Valor comprado em {_rot(mes)}")
        _top_fornecedores(nf)
    with h2, st.container(border=True):
        st.markdown("**Alerta de estoque**")
        itens = _alerta_estoque(unidade_id)
        if itens is None:
            st.caption("Controle de estoque indisponível neste ambiente.")
        elif itens.empty:
            st.caption("Nenhum item em falta ou abaixo do mínimo.")
        else:
            st.caption("Itens mais críticos da Central")
            st.markdown("".join(
                f"<div class='al-item'><span>{html.escape(str(r.nome))}</span>"
                f"<span class='al-tag {'falta' if r.saldo <= 0 else 'baixo'}'>"
                f"{'Em falta' if r.saldo <= 0 else 'Baixo'} · {r.saldo:g}</span></div>"
                for r in itens.itertuples()), unsafe_allow_html=True)
    with h3, st.container(border=True):
        st.markdown("**Resumo por unidade**")
        st.caption(f"Compras de {_rot(mes)}")
        por_un = (nf.groupby("unidade").agg(valor=("valor", "sum"), nfs=("valor", "size"))
                    .reset_index().sort_values("valor", ascending=False))
        st.dataframe(por_un, hide_index=True, width="stretch", column_config={
            "unidade": "Unidade", "nfs": st.column_config.NumberColumn("NFs"),
            "valor": st.column_config.NumberColumn("Valor", format="R$ %.2f")})

    if est and est[0]:
        e1, e2, e3 = st.columns(3)
        with e1:
            ui.card("Itens controlados na Central", est[0], "com contagem ou entrada")
        with e2:
            ui.card("Itens em falta", est[1], "saldo zerado ou negativo", "perigo" if est[1] else "ok")
        with e3:
            ui.card("Abaixo do mínimo", est[2], "só itens com mínimo definido", "alerta" if est[2] else "ok")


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
