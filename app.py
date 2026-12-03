import io
import re
from datetime import date
import pandas as pd
import streamlit as st
import plotly.express as px
from supabase import create_client, Client

st.set_page_config(page_title="Controle de Coletores | TDC", page_icon="📟", layout="wide")

# Visual inspirado no Financeiro Pro: fundo escuro, navegação lateral e cartões limpos.
st.markdown("""
<style>
.stApp { background: #0B1220; color: #E8EEF8; }
[data-testid="stSidebar"] { background: #111A2E; }
[data-testid="stSidebar"] * { color: #E8EEF8 !important; }
.block-container { padding-top: 1.4rem; }
div[data-testid="stMetric"] { background:#111A2E; border:1px solid #263650; padding:16px; border-radius:14px; }
div[data-testid="stForm"] { background:#111A2E; padding:18px; border:1px solid #263650; border-radius:14px; }
.stButton>button, .stDownloadButton>button { border-radius:9px; }
h1,h2,h3 { color:#F4F7FC; }
.small-note { color:#AAB8CC; font-size:0.9rem; }
</style>
""", unsafe_allow_html=True)

st.sidebar.title("📟 CONTROLE DE COLETORES")
st.sidebar.caption("TDC • Gestão de equipamentos")
page = st.sidebar.radio("NAVEGAÇÃO", ["Dashboard", "Coletores", "Quantidade por PDV", "Quantidade por Modelo", "Avariados", "Exportações"], index=0)

def get_client():
    try:
        url = st.secrets["supabase"]["url"]
        key = st.secrets["supabase"]["key"]
        return create_client(url, key)
    except Exception:
        st.error("Configure a conexão do Supabase em .streamlit/secrets.toml. Consulte o README.")
        st.stop()

supabase: Client = get_client()

TABLES = {
    "Coletores": "coletores",
    "Quantidade por PDV": "quantidade_pdv",
    "Quantidade por Modelo": "quantidade_modelo",
    "Avariados": "avariados",
}

COLLECTOR_FIELDS = [
    "serial", "situacao", "usuario_novo", "usuario_antigo", "funcao",
    "galpao_setor", "modelo", "fabricante", "numero_coletor", "finalidade",
    "fornecedor", "data_compra", "nota_fiscal", "status", "detalhes"
]
COLLECTOR_LABELS = {
    "serial":"SERIAL", "situacao":"SITUAÇÃO", "usuario_novo":"USUÁRIO NOVO",
    "usuario_antigo":"USUÁRIO ANTIGO", "funcao":"FUNÇÃO", "galpao_setor":"GALPÃO / SETOR",
    "modelo":"MODELO", "fabricante":"FABRICANTE", "numero_coletor":"NÚMERO DO COLETOR",
    "finalidade":"FINALIDADE", "fornecedor":"FORNECEDOR", "data_compra":"DATA DA COMPRA",
    "nota_fiscal":"NOTA FISCAL", "status":"STATUS", "detalhes":"DETALHES"
}
AVARIADO_FIELDS = ["modelo","setor","usuario","matricula_usuario","onde_defeito","tem_conserto_att","sucata","observacao"]
AVARIADO_LABELS = {
    "modelo":"MODELO", "setor":"SETOR", "usuario":"USUÁRIO",
    "matricula_usuario":"MATRÍCULA DO USUÁRIO", "onde_defeito":"ONDE / QUAL DEFEITO",
    "tem_conserto_att":"TEM CONSERTO (ATT)", "sucata":"SUCATA", "observacao":"OBSERVAÇÃO (COMO ACONTECEU)"
}
SUGGESTED_MODELS = ["UROVO", "ZEBRA", "HONEYWELL", "HPRT", "MOV FEST"]

def fetch(table):
    try:
        result = supabase.table(table).select("*").order("created_at", desc=True).execute()
        return pd.DataFrame(result.data or [])
    except Exception as e:
        st.error(f"Erro ao consultar {table}: {e}")
        return pd.DataFrame()

def save_record(table, payload, record_id=None):
    if record_id:
        supabase.table(table).update(payload).eq("id", record_id).execute()
    else:
        supabase.table(table).insert(payload).execute()

def delete_record(table, record_id):
    supabase.table(table).delete().eq("id", record_id).execute()

def excel_bytes(sheets):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for name, df in sheets.items():
            safe = name[:31]
            if df.empty:
                pd.DataFrame({"INFORMAÇÃO":["Sem registros"]}).to_excel(writer, sheet_name=safe, index=False)
            else:
                export = df.drop(columns=["id","created_at","updated_at"], errors="ignore")
                export.to_excel(writer, sheet_name=safe, index=False)
    output.seek(0)
    return output.getvalue()

def show_table(df, labels=None):
    if df.empty:
        st.info("Nenhum registro cadastrado.")
        return
    view = df.drop(columns=["id","created_at","updated_at"], errors="ignore").copy()
    if labels:
        view = view.rename(columns=labels)
    st.dataframe(view, use_container_width=True, hide_index=True)

def required_text(label, key, default=""):
    return st.text_input(label, value=str(default or ""), key=key)

def collector_form(existing=None, key_prefix="new"):
    existing = existing or {}
    with st.form(f"{key_prefix}_collector_form", clear_on_submit=(existing == {})):
        cols = st.columns(3)
        values = {}
        labels = [COLLECTOR_LABELS[x] for x in COLLECTOR_FIELDS]
        for i, field in enumerate(COLLECTOR_FIELDS):
            with cols[i % 3]:
                if field == "data_compra":
                    raw = existing.get(field)
                    try:
                        d = date.fromisoformat(str(raw)[:10]) if raw else date.today()
                    except Exception:
                        d = date.today()
                    values[field] = st.date_input(COLLECTOR_LABELS[field], value=d, key=f"{key_prefix}_{field}")
                elif field == "detalhes":
                    values[field] = st.text_area(COLLECTOR_LABELS[field], value=str(existing.get(field) or ""), key=f"{key_prefix}_{field}")
                else:
                    values[field] = st.text_input(COLLECTOR_LABELS[field], value=str(existing.get(field) or ""), key=f"{key_prefix}_{field}")
        submitted = st.form_submit_button("Salvar coletor", type="primary", use_container_width=True)
    if submitted:
        missing = [COLLECTOR_LABELS[f] for f in COLLECTOR_FIELDS if not str(values.get(f, "")).strip()]
        if missing:
            st.error("Preencha todos os campos obrigatórios: " + ", ".join(missing))
        else:
            values["data_compra"] = values["data_compra"].isoformat()
            try:
                save_record("coletores", values, existing.get("id"))
                st.success("Coletor salvo com sucesso.")
                st.rerun()
            except Exception as e:
                st.error(f"Não foi possível salvar. Verifique se o SERIAL já existe. Detalhe: {e}")

def generic_crud(table, title, fields, labels, suggestions=None, pdv=False):
    st.title(title)
    df = fetch(table)
    with st.expander("➕ Novo registro", expanded=df.empty):
        with st.form(f"new_{table}", clear_on_submit=True):
            cols = st.columns(2)
            vals = {}
            for i, f in enumerate(fields):
                with cols[i % 2]:
                    if suggestions and f == "modelo":
                        vals[f] = st.selectbox(labels[f], [""] + suggestions + ["Outro / digitar"])
                        if vals[f] == "Outro / digitar":
                            vals[f] = st.text_input("Digite o modelo")
                    elif f == "quantidade":
                        vals[f] = st.number_input(labels[f], min_value=0, step=1, value=0)
                    elif f == "sucata":
                        vals[f] = st.selectbox(labels[f], ["", "SIM", "NÃO"])
                    else:
                        vals[f] = st.text_input(labels[f])
            submitted = st.form_submit_button("Salvar", type="primary")
        if submitted:
            if pdv:
                vals["pdv"] = str(vals.get("pdv", "")).strip().upper()
            missing = [labels[f] for f in fields if str(vals.get(f, "")).strip() == ""]
            if missing:
                st.error("Preencha os campos obrigatórios: " + ", ".join(missing))
            elif pdv and not re.fullmatch(r"[A-Z]{3}", vals.get("pdv","")):
                st.error("O PDV deve conter exatamente três letras maiúsculas. Exemplo: TDC.")
            else:
                try:
                    save_record(table, vals)
                    st.success("Registro salvo.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao salvar: {e}")

    st.subheader("Registros cadastrados")
    if not df.empty:
        show_table(df, labels)
        st.markdown("**Editar ou excluir registro**")
        options = {f"{row.get(fields[0], 'Registro')} • {row.get('id')}": row for _, row in df.iterrows()}
        selected = st.selectbox("Selecione um registro", list(options.keys()), key=f"edit_select_{table}")
        row = options[selected]
        with st.form(f"edit_{table}"):
            vals = {}
            cols = st.columns(2)
            for i, f in enumerate(fields):
                with cols[i % 2]:
                    if f == "quantidade":
                        vals[f] = st.number_input(labels[f], min_value=0, step=1, value=int(row.get(f) or 0), key=f"edit_{table}_{f}")
                    elif f == "sucata":
                        current = str(row.get(f) or "NÃO").upper()
                        vals[f] = st.selectbox(labels[f], ["SIM","NÃO"], index=0 if current=="SIM" else 1, key=f"edit_{table}_{f}")
                    else:
                        vals[f] = st.text_input(labels[f], value=str(row.get(f) or ""), key=f"edit_{table}_{f}")
            c1,c2 = st.columns(2)
            update = c1.form_submit_button("Atualizar", type="primary")
            delete = c2.form_submit_button("Excluir")
        if update:
            if pdv:
                vals["pdv"] = str(vals.get("pdv", "")).strip().upper()
            missing = [labels[f] for f in fields if str(vals.get(f, "")).strip() == ""]
            if missing:
                st.error("Preencha todos os campos: " + ", ".join(missing))
            elif pdv and not re.fullmatch(r"[A-Z]{3}", vals.get("pdv","")):
                st.error("O PDV deve conter exatamente três letras maiúsculas.")
            else:
                try:
                    save_record(table, vals, row["id"])
                    st.success("Registro atualizado.")
                    st.rerun()
                except Exception as e: st.error(f"Erro ao atualizar: {e}")
        if delete:
            try:
                delete_record(table, row["id"])
                st.success("Registro excluído.")
                st.rerun()
            except Exception as e: st.error(f"Erro ao excluir: {e}")
    else:
        st.info("Nenhum registro cadastrado.")

if page == "Dashboard":
    st.title("Dashboard • Controle de Coletores")
    st.caption("Visão geral do parque de coletores da TDC")
    coletores = fetch("coletores")
    pdvs = fetch("quantidade_pdv")
    modelos = fetch("quantidade_modelo")
    avariados = fetch("avariados")
    total = len(coletores)
    av_count = len(avariados)
    substit = 0
    if not coletores.empty and "status" in coletores:
        substit = coletores["status"].astype(str).str.contains("SUBSTITUIR", case=False, na=False).sum()
    m1,m2,m3,m4 = st.columns(4)
    m1.metric("COLETORES CADASTRADOS", total)
    m2.metric("COM DEFEITO / AVARIADOS", av_count)
    m3.metric("SUBSTITUIR", int(substit))
    m4.metric("PDVs CADASTRADOS", len(pdvs))
    m5,m6 = st.columns(2)
    m5.metric("MODELOS CONTROLADOS", len(modelos))
    m6.metric("QUANTIDADE TOTAL POR MODELO", int(modelos["quantidade"].sum()) if not modelos.empty and "quantidade" in modelos else 0)
    left,right = st.columns(2)
    with left:
        st.subheader("Coletores em uso por função")
        if not coletores.empty and "funcao" in coletores:
            chart = coletores["funcao"].fillna("Não informado").value_counts().rename_axis("Função").reset_index(name="Quantidade")
            st.plotly_chart(px.bar(chart, x="Quantidade", y="Função", orientation="h"), use_container_width=True)
        else: st.info("Cadastre coletores para visualizar o gráfico.")
    with right:
        st.subheader("Quantidade geral por modelo")
        if not modelos.empty:
            st.plotly_chart(px.bar(modelos, x="modelo", y="quantidade", text="quantidade"), use_container_width=True)
        else: st.info("Cadastre as quantidades por modelo para visualizar o gráfico.")
    st.subheader("Últimos coletores cadastrados")
    show_table(coletores.head(8), COLLECTOR_LABELS)

elif page == "Coletores":
    st.title("Coletores")
    st.caption("Cadastro patrimonial dos equipamentos. Todos os 15 campos são obrigatórios.")
    with st.expander("➕ Cadastrar novo coletor", expanded=True):
        collector_form()
    df = fetch("coletores")
    st.subheader("Coletores cadastrados")
    if not df.empty:
        q = st.text_input("Pesquisar por serial, usuário, modelo, setor ou status")
        filtered = df
        if q:
            mask = filtered.astype(str).apply(lambda col: col.str.contains(q, case=False, na=False)).any(axis=1)
            filtered = filtered[mask]
        show_table(filtered, COLLECTOR_LABELS)
        st.markdown("**Editar ou excluir coletor**")
        choices = {f"{r.get('serial')} — {r.get('modelo')} ({r.get('id')})":r for _,r in df.iterrows()}
        chosen = st.selectbox("Selecione o coletor", list(choices.keys()))
        selected = choices[chosen]
        with st.expander("Editar coletor selecionado"):
            collector_form(selected, key_prefix=f"edit_{selected['id']}")
            if st.button("Excluir coletor selecionado", key=f"delete_col_{selected['id']}"):
                try:
                    delete_record("coletores", selected["id"])
                    st.success("Coletor excluído.")
                    st.rerun()
                except Exception as e: st.error(f"Erro ao excluir: {e}")
    else:
        st.info("Nenhum coletor cadastrado.")

elif page == "Quantidade por PDV":
    generic_crud("quantidade_pdv", "Quantidade usada em cada PDV",
                 ["pdv","quantidade"], {"pdv":"PDV (3 letras maiúsculas)","quantidade":"QUANTIDADE"},
                 pdv=True)
    st.caption("Exemplos válidos: TDC, PDC. O sistema converte a sigla para maiúsculas.")

elif page == "Quantidade por Modelo":
    generic_crud("quantidade_modelo", "Quantidade geral por modelo",
                 ["modelo","quantidade"], {"modelo":"MODELO","quantidade":"QUANTIDADE"},
                 suggestions=SUGGESTED_MODELS)

elif page == "Avariados":
    generic_crud("avariados", "Avariados",
                 AVARIADO_FIELDS, AVARIADO_LABELS)

elif page == "Exportações":
    st.title("Exportações para Excel")
    st.write("Escolha um módulo ou gere um relatório geral.")
    datasets = {
        "COLETORES": fetch("coletores"),
        "QUANTIDADE POR PDV": fetch("quantidade_pdv"),
        "QUANTIDADE POR MODELO": fetch("quantidade_modelo"),
        "AVARIADOS": fetch("avariados"),
    }
    module = st.selectbox("Exportar módulo", list(datasets.keys()))
    st.download_button("📥 Baixar módulo selecionado (.xlsx)",
                       data=excel_bytes({module: datasets[module]}),
                       file_name=f"{module.lower().replace(' ','_')}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       use_container_width=True)
    st.divider()
    st.subheader("Relatório geral")
    st.download_button("📊 Baixar todos os módulos em abas separadas",
                       data=excel_bytes(datasets),
                       file_name="relatorio_geral_coletores_tdc.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       use_container_width=True)
    combined = []
    for module_name, frame in datasets.items():
        if not frame.empty:
            temp = frame.drop(columns=["id","created_at","updated_at"], errors="ignore").copy()
            temp.insert(0, "MODULO", module_name)
            combined.append(temp)
    combined_df = pd.concat(combined, ignore_index=True, sort=False) if combined else pd.DataFrame({"MODULO":["Sem registros"]})
    st.download_button("📄 Baixar todos os módulos em uma única planilha",
                       data=excel_bytes({"GERAL":combined_df}),
                       file_name="todos_modulos_coletores_tdc.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       use_container_width=True)

st.sidebar.divider()
st.sidebar.caption("Controle de Coletores • TDC")
