"""Tela PÚBLICA do gerente: acesso só por link com código (sem login).
O gerente vê apenas a própria unidade. O código do link nunca é guardado em texto: só o hash.
"""
import hashlib
import re
import unicodedata

import pandas as pd
import streamlit as st
from sqlalchemy import text

import db
import ui

STATUS_ROTULO = {
    "pendente": "Aguardando análise",
    "aprovado": "Aprovado",
    "pedido_na_central": "Será atendido pela Central",
    "comprado": "Comprado",
    "entregue": "Entregue",
    "recusado": "Recusado",
    "cancelado": "Cancelado",
}
TIPO_ROTULO = {"compra": "Pedido de compra", "retirada": "Retirada da Central"}
MAX_PENDENTES = 10
MAX_LINHAS = 200
TOKEN_OK = re.compile(r"^[A-Za-z0-9_-]{20,100}$")

SQL_LINK = """select k.id as link_id, k.escopo, g.id as gerente_id, g.nome as gerente,
       loc.id as local_id, loc.nome as local_nome, loc.recebe_via_central
  from gerente_links k
  join gerente_contatos g on g.id = k.gerente_id
  join locais loc on loc.id = g.local_id
 where k.token_hash = :h and k.ativo and g.ativo and loc.ativo"""

SQL_ACESSO = "update gerente_links set ultimo_acesso = now() where id = :id"

SQL_CATALOGO = """select p.id, p.nome, coalesce(p.unidade_compra, p.unidade_medida, 'un') as unidade,
       coalesce(c.nome, 'Sem categoria') as categoria
  from produtos p left join categorias c on c.id = p.categoria_id
 where p.ativo order by p.nome"""

SQL_COMPRAS_UNIDADE = """select distinct on (i.produto_id) i.produto_id, i.valor_unitario, i.unidade_nf,
       n.data_emissao, count(*) over (partition by i.produto_id) as vezes
  from nfe_itens i join nfe n on n.id = i.nfe_id
 where n.unidade_id = :l and i.produto_id is not null
 order by i.produto_id, n.data_emissao desc, n.id desc"""

SQL_PENDENTES = """select count(*) as n from solicitacoes
 where gerente_id = :g and status = 'pendente'"""

SQL_INS_SOL = """insert into solicitacoes (local_id, gerente_id, tipo, observacao)
 values (:l, :g, :t, :o) returning id"""

SQL_INS_ITEM = """insert into solicitacao_itens (solicitacao_id, produto_id, quantidade, unidade_compra, ultimo_preco, atendimento)
 values (:s, :p, :q, :u, :pr, :a)"""

SQL_INS_NOVO = """insert into solicitacao_itens_novos (solicitacao_id, nome, unidade, observacao)
 values (:s, :n, :u, :o) returning id"""

SQL_INS_ITEM_NOVO = """insert into solicitacao_itens (solicitacao_id, item_novo_id, quantidade, unidade_compra)
 values (:s, :i, :q, :u)"""

SQL_MEUS = """select id, tipo, status, observacao, resposta, criado_em
  from solicitacoes where gerente_id = :g and tipo = :t order by id desc limit 30"""

# Retirada: só o que existe em estoque na Central para esta unidade (saldo menos o já reservado)
SQL_ESTOQUE_INICIADO = "select count(*) as n from estoque_contagens where unidade_id = :l"

SQL_DISPONIVEL = """select p.id, p.nome, coalesce(c.nome, 'Sem categoria') as categoria,
       p.unidade_medida as unidade, (v.saldo - v.reservado)::float as disponivel
  from vw_estoque_unidade v
  join produtos p on p.id = v.produto_id and p.ativo
  left join categorias c on c.id = p.categoria_id
 where v.unidade_id = :l and (v.saldo - v.reservado) > 0
 order by p.nome"""

SQL_DISP_UM = """select (saldo - reservado)::float as d from vw_estoque_unidade
 where unidade_id = :l and produto_id = :p"""

SQL_TRAVA = "select pg_advisory_xact_lock(:k)"

SQL_MEUS_ITENS = """select i.solicitacao_id, coalesce(p.nome, n.nome) as item, (n.id is not null) as novo,
       i.quantidade, i.unidade_compra, i.atendimento, i.qtd_atendida, n.status as status_novo
  from solicitacao_itens i
  left join produtos p on p.id = i.produto_id
  left join solicitacao_itens_novos n on n.id = i.item_novo_id
 where i.solicitacao_id = any(:ids) order by i.solicitacao_id, i.id"""

SQL_CANCELAR = """update solicitacoes set status = 'cancelado', atualizado_em = now()
 where id = :id and gerente_id = :g and status = 'pendente' returning id"""


def _sem_acento(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().strip()


def _fmt_qtd(q) -> str:
    return f"{float(q):g}".replace(".", ",")


def _validar_link(token: str):
    if not TOKEN_OK.match(token or ""):
        return None
    h = hashlib.sha256(token.encode()).hexdigest()
    return db.query_one(SQL_LINK, {"h": h})


def _bloqueado(msg: str):
    st.markdown("### Link inválido ou expirado")
    st.write(msg)
    st.stop()


@st.cache_data(ttl=120, show_spinner=False)
def _catalogo() -> pd.DataFrame:
    return db.query(SQL_CATALOGO)


@st.cache_data(ttl=120, show_spinner=False)
def _compras_unidade(local_id: int) -> pd.DataFrame:
    return db.query(SQL_COMPRAS_UNIDADE, {"l": local_id})


def _tabela_itens(local_id: int) -> pd.DataFrame:
    cat = _catalogo().copy()
    comp = _compras_unidade(local_id)
    df = cat.merge(comp, how="left", left_on="id", right_on="produto_id")
    df["comprou"] = df["produto_id"].notna()
    df["vezes"] = df["vezes"].fillna(0).astype(int)

    def preco(r):
        if not r["comprou"] or pd.isna(r["valor_unitario"]):
            return "—"
        un = str(r["unidade_nf"]).strip() if pd.notna(r["unidade_nf"]) else ""
        return f"{ui.moeda(r['valor_unitario'])}" + (f" / {un}" if un else "")

    def data(r):
        d = r["data_emissao"]
        return d.strftime("%d/%m/%Y") if pd.notna(d) else "—"

    df["ultimo_valor"] = df.apply(preco, axis=1)
    df["ultima_compra"] = df.apply(data, axis=1)
    df["_ord_data"] = pd.to_datetime(df["data_emissao"]).fillna(pd.Timestamp("1900-01-01"))
    # Itens que a unidade já comprou vêm primeiro (mais recentes antes), depois o resto em ordem alfabética
    df = df.sort_values(["comprou", "_ord_data", "nome"], ascending=[False, False, True])
    return df.reset_index(drop=True)


def _enviar(ctx, tipo: str, carrinho: dict, novos: list, obs: str, tabela: pd.DataFrame):
    info = tabela.set_index("id")
    with db.transacao() as conn:
        sid = conn.execute(text(SQL_INS_SOL), {"l": ctx["local_id"], "g": ctx["gerente_id"],
                                               "t": tipo, "o": obs or None}).scalar()
        for pid, qtd in carrinho.items():
            if pid not in info.index:
                continue
            r = info.loc[pid]
            preco = float(r["valor_unitario"]) if pd.notna(r["valor_unitario"]) else None
            conn.execute(text(SQL_INS_ITEM), {"s": sid, "p": int(pid), "q": float(qtd),
                                              "u": r["unidade"], "pr": preco,
                                              "a": "central" if tipo == "retirada" else None})
        for n in novos:
            nid = conn.execute(text(SQL_INS_NOVO), {"s": sid, "n": n["nome"], "u": n["unidade"],
                                                    "o": n.get("obs") or None}).scalar()
            conn.execute(text(SQL_INS_ITEM_NOVO), {"s": sid, "i": nid, "q": float(n["qtd"]),
                                                   "u": n["unidade"]})
    return sid


def _aba_novo(ctx, tipo: str):
    """tipo = 'compra' (pedido de compra) ou 'retirada' (retirada de material na Central)."""
    ss = st.session_state
    kc, kn, ke = f"_carrinho_{tipo}", f"_novos_{tipo}", f"_enviado_{tipo}"
    ss.setdefault(kc, {})
    ss.setdefault(kn, [])
    retirada = tipo == "retirada"
    if ss.get(ke):
        st.success(f"Pedido nº {ss[ke]} enviado. Acompanhe na aba **Meus pedidos**.")
        if st.button("Fazer outro pedido", key=f"outro_{tipo}"):
            ss[ke] = None
            st.rerun()
        return

    tabela = _tabela_itens(ctx["local_id"])
    carrinho: dict = ss[kc]

    if retirada:
        st.caption("Informe a **quantidade** de material que vai **retirar na Central** e clique em "
                   "**Enviar pedido**. Compras vai separar e avisar.")
    else:
        st.caption("Informe a **quantidade** dos itens que precisa **comprar** e clique em **Enviar pedido**. "
                   "Itens que a sua unidade já comprou aparecem primeiro.")
    c1, c2, c3 = st.columns([3, 2, 2])
    busca = c1.text_input("Buscar produto", placeholder="Ex.: saco de lixo, cloro, papel...", key=f"busca_{tipo}")
    cats = ["Todas as categorias"] + sorted(tabela["categoria"].unique().tolist())
    cat = c2.selectbox("Categoria", cats, key=f"cat_{tipo}")
    so_comprados = c3.toggle("Só o que a unidade já comprou", value=False, key=f"soc_{tipo}")

    vis = tabela
    if busca.strip():
        alvo = vis["nome"].map(_sem_acento)
        for t in _sem_acento(busca).split():
            vis = vis[alvo.loc[vis.index].str.contains(re.escape(t), regex=True)]
    if cat != "Todas as categorias":
        vis = vis[vis["categoria"] == cat]
    if so_comprados:
        vis = vis[vis["comprou"]]

    st.write(f"{len(vis)} produto(s) listado(s)")
    ed = pd.DataFrame({
        "_id": vis["id"].astype(int),
        "Produto": vis["nome"],
        "Unidade": vis["unidade"],
        "Último valor pago": vis["ultimo_valor"],
        "Última compra": vis["ultima_compra"],
        "Quantidade": [carrinho.get(int(i), 0.0) for i in vis["id"]],
    }).reset_index(drop=True)
    colunas = ["Produto", "Unidade", "Quantidade"] if retirada else \
        ["Produto", "Unidade", "Último valor pago", "Última compra", "Quantidade"]

    chave = f"ed_{tipo}_" + hashlib.md5(f"{busca}|{cat}|{so_comprados}".encode()).hexdigest()[:10]
    res = st.data_editor(
        ed, key=chave, hide_index=True, height=430, width="stretch",
        disabled=["Produto", "Unidade", "Último valor pago", "Última compra"],
        column_order=colunas,
        column_config={
            "Quantidade": st.column_config.NumberColumn("Quantidade", min_value=0.0, max_value=100000.0,
                                                        step=1.0, format="%g"),
        },
    )
    for _, r in res.iterrows():
        pid, q = int(r["_id"]), r["Quantidade"]
        if pd.notna(q) and q > 0:
            carrinho[pid] = float(q)
        else:
            carrinho.pop(pid, None)

    if not retirada:
        with st.expander("Não achou o item? Peça um item novo"):
            with st.form("novo_item", clear_on_submit=True):
                n1, n2, n3 = st.columns([4, 2, 2])
                nome = n1.text_input("Nome do item (com marca/tamanho, se souber)")
                un = n2.selectbox("Unidade", ui.UNIDADES_MEDIDA)
                qtd = n3.number_input("Quantidade", min_value=0.0, step=1.0, value=1.0)
                obs_n = st.text_input("Observação (opcional)")
                if st.form_submit_button("Adicionar ao pedido"):
                    nome = (nome or "").strip()
                    existentes = set(tabela["nome"].map(_sem_acento))
                    if len(nome) < 3:
                        st.warning("Escreva o nome do item.")
                    elif qtd <= 0:
                        st.warning("Informe a quantidade.")
                    elif _sem_acento(nome) in existentes:
                        st.warning("Este item já existe na lista acima. Use a busca e informe a quantidade.")
                    elif len(ss[kn]) >= 20:
                        st.warning("Limite de 20 itens novos por pedido.")
                    else:
                        ss[kn].append({"nome": nome[:150], "unidade": un, "qtd": float(qtd),
                                       "obs": (obs_n or "").strip()[:200]})
                        st.rerun()

    st.divider()
    st.subheader("Resumo do pedido")
    nomes = tabela.set_index("id")
    linhas = [{"Item": nomes.loc[p, "nome"], "Quantidade": _fmt_qtd(q), "Unidade": nomes.loc[p, "unidade"],
               "Tipo": "Catálogo"} for p, q in carrinho.items() if p in nomes.index]
    linhas += [{"Item": n["nome"], "Quantidade": _fmt_qtd(n["qtd"]), "Unidade": n["unidade"],
                "Tipo": "Item novo (a aprovar)"} for n in ss[kn]]
    if linhas:
        st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
        if ss[kn]:
            rem = st.selectbox("Remover item novo", ["—"] + [n["nome"] for n in ss[kn]], key=f"rem_{tipo}")
            if rem != "—" and st.button("Remover", key=f"remb_{tipo}"):
                ss[kn] = [n for n in ss[kn] if n["nome"] != rem]
                st.rerun()
    else:
        st.info("Nenhum item no pedido ainda.")

    obs = st.text_area("Observação para Compras (opcional)", max_chars=500, key=f"obs_{tipo}")
    if st.button("Enviar pedido", type="primary", disabled=not linhas, key=f"env_{tipo}"):
        if len(linhas) > MAX_LINHAS:
            st.error(f"Máximo de {MAX_LINHAS} itens por pedido.")
            return
        pend = db.query_one(SQL_PENDENTES, {"g": ctx["gerente_id"]})["n"]
        if pend >= MAX_PENDENTES:
            st.error("Você já tem muitos pedidos aguardando análise. Aguarde Compras responder.")
            return
        try:
            sid = _enviar(ctx, tipo, dict(carrinho), list(ss[kn]), obs.strip(), tabela)
        except Exception:
            st.error("Não foi possível enviar o pedido. Tente de novo; se continuar, avise Compras.")
            return
        db.registrar("pedido_enviado", "solicitacoes", sid, f"{tipo} · unidade {ctx['local_nome']}")
        ss[kc], ss[kn], ss[ke] = {}, [], sid
        st.rerun()


class _SaldoMudou(Exception):
    def __init__(self, itens):
        super().__init__("saldo mudou")
        self.itens = itens


@st.cache_data(ttl=20, show_spinner=False)
def _disponivel(local_id: int) -> pd.DataFrame:
    return db.query(SQL_DISPONIVEL, {"l": local_id})


def _enviar_retirada(ctx, carrinho: dict, obs: str, tabela: pd.DataFrame):
    """Confere o saldo DE NOVO dentro da transação (com trava por unidade) antes de gravar."""
    info = tabela.set_index("id")
    with db.transacao() as conn:
        conn.execute(text(SQL_TRAVA), {"k": 9100000 + int(ctx["local_id"])})
        faltam = []
        for pid, qtd in carrinho.items():
            d = conn.execute(text(SQL_DISP_UM), {"l": ctx["local_id"], "p": int(pid)}).scalar()
            if d is None or float(qtd) > float(d) + 1e-9:
                faltam.append(info.loc[pid, "nome"] if pid in info.index else str(pid))
        if faltam:
            raise _SaldoMudou(faltam)
        sid = conn.execute(text(SQL_INS_SOL), {"l": ctx["local_id"], "g": ctx["gerente_id"],
                                               "t": "retirada", "o": obs or None}).scalar()
        for pid, qtd in carrinho.items():
            conn.execute(text(SQL_INS_ITEM), {"s": sid, "p": int(pid), "q": float(qtd),
                                              "u": info.loc[pid, "unidade"], "pr": None, "a": "central"})
    return sid


def _aba_retirada(ctx):
    ss = st.session_state
    kc, ke = "_carrinho_retirada", "_enviado_retirada"
    ss.setdefault(kc, {})
    if ss.get(ke):
        st.success(f"Retirada nº {ss[ke]} enviada. Acompanhe na aba **Meus pedidos**.")
        if st.button("Fazer outra retirada", key="outra_ret"):
            ss[ke] = None
            st.rerun()
        return
    if db.query_one(SQL_ESTOQUE_INICIADO, {"l": ctx["local_id"]})["n"] == 0:
        st.info("O estoque da sua unidade ainda não foi iniciado. Fale com o setor de Compras.")
        return

    tabela = _disponivel(ctx["local_id"])
    carrinho: dict = ss[kc]
    st.caption("Estes são os itens da sua unidade que estão **disponíveis na Central**. Informe a quantidade que "
               "vai retirar e clique em **Enviar retirada**. Compras vai separar e avisar.")
    if tabela.empty:
        st.info("Não há material da sua unidade disponível na Central no momento.")
        return
    c1, c2 = st.columns([3, 2])
    busca = c1.text_input("Buscar produto", placeholder="Ex.: saco de lixo, cloro, papel...", key="busca_ret")
    cats = ["Todas as categorias"] + sorted(tabela["categoria"].unique().tolist())
    cat = c2.selectbox("Categoria", cats, key="cat_ret")
    vis = tabela
    if busca.strip():
        alvo = vis["nome"].map(_sem_acento)
        for t in _sem_acento(busca).split():
            vis = vis[alvo.loc[vis.index].str.contains(re.escape(t), regex=True)]
    if cat != "Todas as categorias":
        vis = vis[vis["categoria"] == cat]

    st.write(f"{len(vis)} produto(s) disponível(is)")
    ed = pd.DataFrame({
        "_id": vis["id"].astype(int),
        "Produto": vis["nome"],
        "Unidade": vis["unidade"],
        "Disponível": vis["disponivel"],
        "Quantidade": [carrinho.get(int(i), 0.0) for i in vis["id"]],
    }).reset_index(drop=True)
    chave = "ed_ret_" + hashlib.md5(f"{busca}|{cat}".encode()).hexdigest()[:10]
    res = st.data_editor(
        ed, key=chave, hide_index=True, height=430, width="stretch",
        disabled=["Produto", "Unidade", "Disponível"],
        column_order=["Produto", "Unidade", "Disponível", "Quantidade"],
        column_config={
            "Disponível": st.column_config.NumberColumn("Disponível", format="%g"),
            "Quantidade": st.column_config.NumberColumn("Quantidade", min_value=0.0, max_value=100000.0,
                                                        step=1.0, format="%g"),
        },
    )
    for _, r in res.iterrows():
        pid, q = int(r["_id"]), r["Quantidade"]
        if pd.notna(q) and q > 0:
            carrinho[pid] = float(q)
        else:
            carrinho.pop(pid, None)

    st.divider()
    st.subheader("Resumo da retirada")
    info = tabela.set_index("id")
    linhas, acima = [], []
    for p, q in carrinho.items():
        if p not in info.index:
            continue
        if q > float(info.loc[p, "disponivel"]) + 1e-9:
            acima.append(info.loc[p, "nome"])
        linhas.append({"Item": info.loc[p, "nome"], "Quantidade": _fmt_qtd(q), "Unidade": info.loc[p, "unidade"],
                       "Disponível": _fmt_qtd(info.loc[p, "disponivel"])})
    if linhas:
        st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
    else:
        st.info("Nenhum item na retirada ainda.")
    if acima:
        st.error("A quantidade é maior que a disponível em: " + "; ".join(acima) + ". Corrija para continuar.")

    obs = st.text_area("Observação para Compras (opcional)", max_chars=500, key="obs_ret")
    if st.button("Enviar retirada", type="primary", disabled=not linhas or bool(acima), key="env_ret"):
        if len(linhas) > MAX_LINHAS:
            st.error(f"Máximo de {MAX_LINHAS} itens por pedido.")
            return
        pend = db.query_one(SQL_PENDENTES, {"g": ctx["gerente_id"]})["n"]
        if pend >= MAX_PENDENTES:
            st.error("Você já tem muitos pedidos aguardando análise. Aguarde Compras responder.")
            return
        try:
            sid = _enviar_retirada(ctx, dict(carrinho), obs.strip(), tabela)
        except _SaldoMudou as e:
            _disponivel.clear()
            st.error("O saldo mudou e não há quantidade suficiente de: " + "; ".join(e.itens) +
                     ". A lista foi atualizada. Confira as quantidades e envie de novo.")
            return
        except Exception:
            st.error("Não foi possível enviar a retirada. Tente de novo; se continuar, avise Compras.")
            return
        db.registrar("pedido_enviado", "solicitacoes", sid, f"retirada · unidade {ctx['local_nome']}")
        _disponivel.clear()
        ss[kc], ss[ke] = {}, sid
        st.rerun()


def _aba_meus(ctx, tipo: str = "compra"):
    meus = db.query(SQL_MEUS, {"g": ctx["gerente_id"], "t": tipo})
    if meus.empty:
        st.info("Você ainda não enviou pedidos.")
        return
    itens = db.query(SQL_MEUS_ITENS, {"ids": [int(i) for i in meus["id"]]})
    meus["criado_em"] = pd.to_datetime(meus["criado_em"], utc=True).dt.tz_convert("America/Sao_Paulo")
    for _, p in meus.iterrows():
        rot = STATUS_ROTULO.get(p["status"], p["status"])
        if p["tipo"] == "retirada" and p["status"] == "entregue":
            rot = "Retirado"
        with st.expander(f"{TIPO_ROTULO.get(p['tipo'], 'Pedido')} nº {p['id']} · "
                         f"{p['criado_em']:%d/%m/%Y %H:%M} · {rot}"):
            its = itens[itens["solicitacao_id"] == p["id"]]
            tab = pd.DataFrame({
                "Item": its["item"] + its["novo"].map(lambda x: " (item novo)" if x else ""),
                "Quantidade": its["quantidade"].map(_fmt_qtd),
                "Unidade": its["unidade_compra"],
                "Atendimento": its["atendimento"].map({"central": "Central", "compra": "Compra"}).fillna("—"),
            })
            st.dataframe(tab, hide_index=True, width="stretch")
            if p["observacao"]:
                st.caption(f"Sua observação: {p['observacao']}")
            if p["resposta"]:
                st.info(f"Resposta de Compras: {p['resposta']}")
            if p["status"] == "pendente" and st.button("Cancelar este pedido", key=f"canc_{p['id']}"):
                if db.execute(SQL_CANCELAR, {"id": int(p["id"]), "g": ctx["gerente_id"]}):
                    db.registrar("pedido_cancelado", "solicitacoes", int(p["id"]), "cancelado pelo gerente")
                st.rerun()


def render(token: str):
    st.markdown("<style>[data-testid='stSidebar'],[data-testid='stSidebarCollapsedControl'],"
                "[data-testid='collapsedControl']{display:none}</style>", unsafe_allow_html=True)
    ctx = _validar_link(token)
    if ctx is None:
        _bloqueado("Peça um novo link para o setor de Compras.")
    ctx = dict(ctx)
    if not st.session_state.get("_acesso_ok"):
        db.execute(SQL_ACESSO, {"id": ctx["link_id"]})
        st.session_state["_acesso_ok"] = True

    if ctx["escopo"] == "retirada":
        if not ctx["recebe_via_central"]:
            _bloqueado("Esta unidade não retira material da Central.")
        st.title(f"Retirada de material · {ctx['local_nome']}")
        st.caption(f"Olá, {ctx['gerente']}. Este link é pessoal: não encaminhe a outras pessoas.")
        aba1, aba2 = st.tabs(["Retirada da Central", "Minhas retiradas"])
        with aba1:
            _aba_retirada(ctx)
        with aba2:
            _aba_meus(ctx, "retirada")
        return

    st.title(f"Pedido de compra · {ctx['local_nome']}")
    st.caption(f"Olá, {ctx['gerente']}. Este link é pessoal: não encaminhe a outras pessoas.")
    aba1, aba2 = st.tabs(["Pedido de compra", "Meus pedidos"])
    with aba1:
        _aba_novo(ctx, "compra")
    with aba2:
        _aba_meus(ctx, "compra")
