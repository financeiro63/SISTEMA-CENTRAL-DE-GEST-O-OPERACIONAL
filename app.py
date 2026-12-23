"""SISTEMA CENTRAL DE GESTÃO OPERACIONAL — MANTA
Arquivo principal: login, menu e navegação.
"""
import streamlit as st

from pathlib import Path  # noqa: E402

_icone = Path(__file__).parent / "assets" / "favicon.png"
st.set_page_config(page_title="Gestão Operacional · Manta",
                   page_icon=str(_icone) if _icone.exists() else ":material/pool:", layout="wide")

import auth  # noqa: E402
import db  # noqa: E402
import ui  # noqa: E402
from telas import (backup, conta, dashboard, fornecedores, itens, links_gerentes, notas, produtos,  # noqa: E402
                   estoque, solicitacao_link, solicitacoes, unidades, usuarios)

ui.aplicar_estilo()

# ---- Conexão com o banco ---------------------------------------------
try:
    existe_usuario = db.query_one("select 1 as ok from usuarios limit 1") is not None
except Exception as erro:
    db.get_engine.clear()  # descarta a conexão antiga: o próximo F5 já lê os Secrets novos
    st.error("Não foi possível conectar ao banco de dados. Confira os Secrets do app "
             "(seção [database]) e se o schema.sql foi executado no Supabase.")
    with st.expander("Detalhe técnico"):
        st.code(type(erro).__name__ + ": " + str(erro)[:500])
    st.stop()

# ---- Link público do gerente (sem login): ?t=<código> ----------------------
_codigo_link = st.query_params.get("t")
if _codigo_link:
    solicitacao_link.render(str(_codigo_link))
    st.stop()

# ---- Login -------------------------------------------------------------
if not existe_usuario:
    auth.tela_primeiro_acesso()
    st.stop()

usuario = auth.usuario_atual()
if usuario is None:
    auth.tela_login()
    st.stop()

# Revalida a cada acesso: usuário desativado ou com perfil alterado perde o acesso na hora
reg = db.query_one(
    """select u.perfil, u.local_id, u.ativo, u.trocar_senha, l.nome as local_nome
       from usuarios u left join locais l on l.id = u.local_id where u.id = :id""",
    {"id": usuario["id"]},
)
if reg is None or not reg["ativo"]:
    auth.sair()
usuario.update({k: reg[k] for k in ("perfil", "local_id", "trocar_senha", "local_nome")})

if usuario.get("trocar_senha"):
    st.title("Defina sua senha")
    auth.tela_trocar_senha(obrigatoria=True)
    st.stop()

# ---- Menu conforme o perfil -----------------------------------------
P = st.Page
paginas = {
    "Principal": [P(dashboard.render, title="Dashboard", icon=":material/dashboard:", default=True)],
    "Compras": [P(notas.render, title="Notas Fiscais", icon=":material/receipt_long:", url_path="notas"),
                P(itens.render, title="Itens comprados", icon=":material/shopping_cart:", url_path="itens")],
}
if usuario["perfil"] in ("gestor", "compras"):
    _pend = solicitacoes.contagem()
    paginas["Estoque e pedidos"] = [
        P(estoque.render, title="Estoque", icon=":material/warehouse:", url_path="estoque"),
        P(solicitacoes.render, title="Pedidos" + (f" ({_pend})" if _pend else ""),
          icon=":material/inbox:", url_path="pedidos"),
        P(links_gerentes.render, title="Links dos gerentes", icon=":material/link:", url_path="links"),
    ]
_cadastros = [
    P(unidades.render, title="Unidades", icon=":material/apartment:", url_path="unidades"),
    P(produtos.render, title="Produtos", icon=":material/inventory_2:", url_path="produtos"),
    P(fornecedores.render, title="Fornecedores", icon=":material/local_shipping:", url_path="fornecedores"),
]
paginas["Cadastros"] = [_cadastros[1]] if usuario["perfil"] == "gerente" else _cadastros  # gerente só consulta produtos

admin = [P(conta.render, title="Minha conta", icon=":material/person:", url_path="conta")]
if usuario["perfil"] == "gestor":
    admin = [
        P(usuarios.render, title="Usuários", icon=":material/manage_accounts:", url_path="usuarios"),
        P(backup.render, title="Backup", icon=":material/backup:", url_path="backup"),
    ] + admin
paginas["Administração"] = admin

with st.sidebar:
    st.markdown(
        f"<div class='user-box'><div class='n'>{usuario['nome']}</div>"
        f"<div class='p'>{auth.PERFIS[usuario['perfil']]}"
        + (f" · {usuario['local_nome']}" if usuario.get("local_nome") else "")
        + "</div></div>", unsafe_allow_html=True)
    if st.button("Sair", width="stretch", icon=":material/logout:"):
        auth.sair()

_logo = ui.caminho_asset("logo_marca_amarela.png")
if _logo:
    st.logo(_logo, size="large")

st.navigation(paginas).run()
