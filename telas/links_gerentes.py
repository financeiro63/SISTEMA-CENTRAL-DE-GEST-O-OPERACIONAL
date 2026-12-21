"""Tela interna (Gestor e Compras): gerar, enviar por WhatsApp e revogar os links de cada gerente.
Cada gerente pode ter um link de PEDIDOS (compra) e, nas unidades que retiram da Central
(712 Norte, 702 Sul, 610 Sul), um link de RETIRADA separado."""
import hashlib
import secrets
from urllib.parse import quote

import pandas as pd
import streamlit as st
from sqlalchemy import text

import auth
import db
import ui

ESCOPOS = {
    "pedidos": {"titulo": "Link de pedidos de compra", "msg": "fazer os pedidos de compra da unidade"},
    "retirada": {"titulo": "Link de retirada da Central",
                 "msg": "pedir a retirada de material da Central para a unidade"},
}

SQL_GERENTES = """select g.id, g.nome, l.nome as unidade, l.recebe_via_central, g.whatsapp, g.ativo
  from gerente_contatos g join locais l on l.id = g.local_id
 order by l.nome, g.nome"""

SQL_LINKS = """select gerente_id, escopo,
       count(*) filter (where ativo) as ativos,
       max(criado_em) filter (where ativo) as criado_em,
       max(ultimo_acesso) as ultimo_acesso
  from gerente_links group by gerente_id, escopo"""

SQL_REVOGAR = """update gerente_links set ativo = false, revogado_em = now()
 where gerente_id = :g and escopo = :e and ativo"""

SQL_NOVO_LINK = """insert into gerente_links (gerente_id, token_hash, escopo) values (:g, :h, :e) returning id"""


def _fmt(dt) -> str:
    if dt is None or pd.isna(dt):
        return "—"
    return pd.to_datetime(dt, utc=True).tz_convert("America/Sao_Paulo").strftime("%d/%m/%Y %H:%M")


def render():
    u = auth.usuario_atual()
    if u["perfil"] not in ("gestor", "compras"):
        ui.sem_permissao()
    st.title("Links dos gerentes")
    st.caption("Cada gerente tem links pessoais, sem senha: um para **pedidos de compra** e, nas unidades que "
               "retiram da Central, outro para **retirada**. Gerar um link novo **cancela o anterior do mesmo "
               "tipo**. O link aparece uma única vez, logo depois de gerado.")

    padrao = st.secrets.get("app_url", "https://gestao-manta.streamlit.app")
    base = st.text_input("Endereço do app (confira antes de enviar)", value=padrao).strip().rstrip("/")

    ger = db.query(SQL_GERENTES)
    if ger.empty:
        st.info("Nenhum gerente cadastrado em gerente_contatos.")
        return
    links = db.query(SQL_LINKS)
    info = {(int(r["gerente_id"]), r["escopo"]): r for _, r in links.iterrows()}

    for _, g in ger.iterrows():
        gid = int(g["id"])
        with st.container(border=True):
            st.markdown(f"**{g['nome']}** · {g['unidade']}" + ("" if g["ativo"] else " · *inativo*"))
            if not g["ativo"]:
                continue
            escopos = ["pedidos"] + (["retirada"] if g["recebe_via_central"] else [])
            for esc in escopos:
                r = info.get((gid, esc))
                ativos = int(r["ativos"]) if r is not None else 0
                a, b = st.columns([3, 2])
                a.markdown(ESCOPOS[esc]["titulo"])
                a.caption(f"Link ativo: {'sim' if ativos else 'não'} · gerado em "
                          f"{_fmt(r['criado_em']) if r is not None else '—'} · último acesso "
                          f"{_fmt(r['ultimo_acesso']) if r is not None else '—'}")
                if b.button("Gerar novo link", key=f"gera_{gid}_{esc}", type="primary"):
                    token = secrets.token_urlsafe(32)
                    h = hashlib.sha256(token.encode()).hexdigest()
                    with db.transacao() as conn:
                        conn.execute(text(SQL_REVOGAR), {"g": gid, "e": esc})
                        lid = conn.execute(text(SQL_NOVO_LINK), {"g": gid, "h": h, "e": esc}).scalar()
                    db.registrar("link_gerado", "gerente_links", int(lid), f"{esc} · gerente {g['nome']}")
                    st.session_state[f"url_{gid}_{esc}"] = f"{base}/?t={token}"
                if ativos and b.button("Revogar link", key=f"rev_{gid}_{esc}"):
                    db.execute(SQL_REVOGAR, {"g": gid, "e": esc})
                    db.registrar("link_revogado", "gerente_contatos", gid, f"{esc} · gerente {g['nome']}")
                    st.session_state.pop(f"url_{gid}_{esc}", None)
                    st.rerun()
                url = st.session_state.get(f"url_{gid}_{esc}")
                if url:
                    st.code(url, language=None)
                    msg = (f"Olá {g['nome']}, segue seu link para {ESCOPOS[esc]['msg']} ({g['unidade']}): "
                           f"{url}\nÉ pessoal, não encaminhe.")
                    st.link_button("Enviar pelo WhatsApp", f"https://wa.me/{g['whatsapp']}?text={quote(msg)}")
