import io
import re
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st
from supabase import create_client, Client


st.set_page_config(
    page_title="Controle de Coletores | TDC",
    page_icon="📟",
    layout="wide",
)

st.markdown("""
<style>
.stApp { background: #0B1220; color: #E8EEF8; }
[data-testid="stSidebar"] { background: #111A2E; }
[data-testid="stSidebar"] * { color: #E8EEF8 !important; }
.block-container { padding-top: 1.4rem; }
div[data-testid="stMetric"] {
    background:#111A2E; border:1px solid #263650;
    padding:16px; border-radius:14px;
}
div[data-testid="stForm"] {
    background:#111A2E; padding:18px;
    border:1px solid #263650; border-radius:14px;
}
.stButton>button, .stDownloadButton>button { border-radius:9px; }
h1,h2,h3 { color:#F4F7FC; }
.small-note { color:#AAB8CC; font-size:0.9rem; }
</style>
""", unsafe_allow_html=True)

st.sidebar.title("📟 CONTROLE DE COLETORES")
st.sidebar.caption("TDC • Gestão de equipamentos")
page = st.sidebar.radio(
    "NAVEGAÇÃO",
    [
        "Dashboard",
        "Cadastro de Ferramentas",
        "Coletores",
        "Quantidade por PDV",
        "Quantidade por Modelo",
        "Avariados",
        "Exportações",
    ],
    index=0,
)


def get_client():
    try:
        url = st.secrets["supabase"]["url"]
        key = st.secrets["supabase"]["key"]
        return create_client(url, key)
    except Exception:
        st.error(
            "Configure a conexão do Supabase em "
            ".streamlit/secrets.toml. Consulte o README."
        )
        st.stop()


supabase: Client = get_client()

TABLES = {
    "Coletores": "coletores",
    "Quantidade por PDV": "quantidade_pdv",
    "Quantidade por Modelo": "quantidade_modelo",
    "Avariados": "avariados",
}

COLLECTOR_FIELDS = [
    "serial", "situacao", "usuario_novo", "matricula", "usuario_antigo", "funcao",
    "galpao_setor", "pdv", "modelo", "fabricante", "numero_coletor", "finalidade",
    "fornecedor", "data_compra", "nota_fiscal", "status", "detalhes",
]

COLLECTOR_LABELS = {
    "serial": "SERIAL",
    "situacao": "SITUAÇÃO",
    "usuario_novo": "USUÁRIO NOVO",
    "matricula": "MATRÍCULA",
    "usuario_antigo": "USUÁRIO ANTIGO / RESPONSÁVEL",
    "pdv": "PDV",
    "funcao": "FUNÇÃO",
    "galpao_setor": "GALPÃO / SETOR",
    "modelo": "MODELO",
    "fabricante": "FABRICANTE",
    "numero_coletor": "NÚMERO DO COLETOR",
    "finalidade": "FINALIDADE",
    "fornecedor": "FORNECEDOR",
    "data_compra": "DATA DA COMPRA",
    "nota_fiscal": "NOTA FISCAL",
    "status": "STATUS",
    "detalhes": "DETALHES",
}

AVARIADO_FIELDS = [
    "serial", "modelo", "setor", "usuario", "matricula_usuario",
    "onde_defeito", "tem_conserto_att", "sucata", "status", "observacao",
]

AVARIADO_LABELS = {
    "serial": "NÚMERO DE SÉRIE",
    "modelo": "MODELO",
    "setor": "SETOR",
    "usuario": "USUÁRIO",
    "matricula_usuario": "MATRÍCULA DO USUÁRIO",
    "onde_defeito": "ONDE / QUAL DEFEITO",
    "tem_conserto_att": "TEM CONSERTO (ATT)",
    "sucata": "SUCATA",
    "status": "SITUAÇÃO DO REPARO",
    "observacao": "OBSERVAÇÃO (COMO ACONTECEU)",
}

SUGGESTED_MODELS = ["UROVO", "HONEYWELL", "ZEBRA", "HPRT", "MOV FEST"]

FUNCOES_PADRAO = [
    "SEPARACAO", "SEPARACAO CEL", "CONFERENTE REC", "CONFERENTE EXP",
    "EMPILHADOR", "CONTROLE ESTOQUE",
]
MODELOS_PADRAO = ["UROVO", "HONEYWELL", "ZEBRA", "HPRT", "MOV FEST"]
FINALIDADES_PADRAO = ["OPERAÇÃO", "ADMINISTRATIVO", "TI"]
GALPOES_PADRAO = [
    "G1 - TAD", "G2 - TAD", "G4 - TAD", "G5 - TDC", "G6 - TDC",
    "G7 - TAD", "G8 - OTE", "G9 - TAD", "G10 - ATT", "G11- ATT",
    "G13 - TAD", "G14 - TAD", "G15 - TAD",
]
FABRICANTES_PADRAO = ["UROVO", "HONEYWELL", "ZEBRA", "HPRT", "MOV FEST"]

# Seriais informados pelo usuário: o modelo é preenchido automaticamente.
SERIAIS_POR_MODELO = {
    "HONEYWELL": """19010B5125 19010B5542 19057B00B1 19010B5BBA 19056BD644 19056BD696 19057BOOC8 195700B1 19010B5AD8 19056BD48D 19010B484C 19010B4ADE 19010B4D29 19010B4DB7 19010B4FBE 19010B5855 19010B5907 19010B591B 19010B593F 19010B5965 19032B3D7C 19010B5970 19052B5D70 19056BD535 19056BD5F8 19056BD6A6 19056B6BC8 19056BD0FC 19057B0103 19010B58A6 19056B018B 19056BD190 19056BD2AB 19056BD56B 19056BD595 19056BD604 19056BD6C0 19056BD6CD 19056BD6A3 19056BD6AA 19056BDC3 19057B00B8 19057B0037 19057B013F 19057B0146""".split(),
    "MOV FEST": """MT22BR50260400534 MT22BR50260400428 MT22BR50260900597 MT22BR50260900900 MT22BR50260900653 MT22BR50260900640 MT22BR50260900635 MT22BR50260900954 MT22BR50260900578 MT22BR50260900891 MT22BR50260900957 MT22BR50260900585 MT22BR50260900612 MT22BR50260900604 MT22BR50260900720 MT22BR50260900579 MT22BR50260900648 MT22BR50260900958 MT22BR50260900849 MT22BR50260900901 MT22BR50260900470 MT22BR50260900850 MT22BR50260900587 MT22BR50260900920 MT22BR50260900830 MT22BR50260900723 MT22BR50260900715 MT22BR50260900513 MT22BR50260900716 MT22BR50260900517 MT22BR50260900762 MT22BR50260900560 MT22BR50260900528 MT22BR50260900557 MT22BR50260900511 MT22BR50260900709 MT22BR50260900455 MT22BR50260900778 MT22BR50260900823 MT22BR50260900502 MT22BR50260900507 MT22BR50260900508 MT22BR50260900638 MT22BR50260900526 MT22BR50260900561 MT22BR50260900713 MT22BR50260900714 MT22BR50260900771 MT22BR50260900819 MT22BR50260900630""".split(),
    "UROVO": """1112322003035 1742521099313 1742516001459 1742516001464 1112322003036 1742443002992 1112322003040 111233009948 1112322003006 1112338010082 1112338009943 1112322003038 1112338009949 1742443002997 1112322003034 1112338010062 1742516001461 1112322003041 1742516001244 1112322003039""".split(),
    "ZEBRA": """22071523023116 22071523023141 22071523023436 22071523023760 22172523024900 22172523025887 22174523023537 22174523263 2227523023733 22286523029023 22287523022345 22287523023375 22287523023697 22287523023941 22288523021989 23101523021615 23101523021648 23101523022223 23101523022703 23102523020799 23102523021612 23102523022338 23104523020788""".split(),
}
SERIAL_MODELO = {serial: modelo for modelo, seriais in SERIAIS_POR_MODELO.items() for serial in seriais}

# Cada fabricante/modelo possui sua própria numeração de coletores.
# Os números se repetem entre modelos porque a relação foi fornecida assim.
SERIAL_NUMERO_COLETOR = {
    serial: str(numero)
    for modelo, seriais in SERIAIS_POR_MODELO.items()
    for numero, serial in enumerate(seriais, start=1)
}

# Relação de usuários e matrículas fornecida para preenchimento automático.
USUARIOS_MATRICULAS = {
    "TDC - GOMES EST": "322180", "TDC - THIALLISS": "898478", "TDC - CLODOMIR": "398225",
    "TDC - CASTRO": "583600", "TDC - DO VALE": "614270", "TDC - JOSE MARC": "667056",
    "TDC - IVANELSON": "702480", "TDC - RICK": "711551", "TDC - RICARDO M": "712027",
    "TDC - JOSE FILH": "435899", "TDC - GILSON G.": "625817", "TDC - KLEBERTH": "492388",
    "TDC - FABIO GOM": "564800", "TDC - NUNES": "549576", "DGO - DAS CHAGA": "518808",
    "TDC - AGUIAR": "696153", "TDC - LAPA": "666637", "TDC - ALVES TOP": "852368",
    "TDC - VITORIANO": "236", "G7 - CLAUDIO": "888290", "TDC - HELIOSMAR": "892360",
    "TDC - KELSON": "895245", "TDC - LINDON J.": "830879", "TDC - MATEUS": "896809",
    "TDC - Fco. Araú": "898475", "TDC - EDNARDO": "898837", "G14 - JAMYSSON": "899228",
    "TDC - PEDRO H.": "898200", "TDC - ITALO": "898975", "TDC - JOSIVALDO": "898976",
    "TDC - DOUGLAS": "303100", "TDC - ELITONIO": "264270", "TDC - RONYERIO": "641600",
    "TDC - VANDERLEY": "435163", "TDC - R.SILVA": "728934", "TDC - MIRANDA": "674052",
    "TDC - WILSON": "744573", "TDC - FARIAS": "518824", "TDC - MORAES": "687561",
    "TDC - GILSON S.": "285919", "TDC - DE ASSIS": "613649", "TDC - CALDAS": "674044",
    "TDC - MOURA": "762512", "TDC - GABRIEL": "476790", "TDC - VINICIUS": "801453",
    "TDC - PAULO ROB": "606790", "TDC - DARCIO": "537985", "TDC - FRANCISCO": "672068",
    "TDC - ENDSON": "877158", "TDC - ALEXANDRE": "801470", "G7 - ISAIAS": "829730",
    "TDC - THACIO ES": "896373", "TDC - BENEDI G1": "896815", "TDC - KELLYSON": "896818",
    "G14 - DANILO A": "896899", "G14 - GUSTAVO O": "896832", "TDC - TIAGO": "897572",
    "TDC - ADRIANO": "474550", "TDC - ANTONIO J": "902461", "TDC - CARDOSO E": "899216",
    "TDC - FLAVIO A.": "899215", "TDC - MARIA CLA": "899704", "TDC - BRENDA": "899871",
    "TDC - EDVALDO": "667528", "TDC - ADALBERTO": "687553", "TDC - ALAN": "285862",
    "TDC - VELOSO": "467529", "TDC - VIEIRA": "816590", "TDC - GENILSON": "591238",
    "TDC - REIS": "606812", "TDC - CESAR": "261831", "TDC - JULIANO E": "896490",
    "TDC - ANDRE": "726184", "TDC - HUGO": "860999", "TDC - DENIVAN": "740241",
    "TDC - WILLAMS": "885258", "TDC - HENRIQUE": "888311", "G7 - THOMAS AL": "900242",
    "TDC - LIRA": "342300", "TDC - EMANUEL": "555", "TDC - WESLLY": "896488",
    "G1 - GUILHERME": "897573", "TDC - NATANAEL": "898977", "TDC - JOAO GABR": "903907",
    "G2 - GISLANDO": "904928", "G1 - DE PAULA": "899536", "TDC - TIAGO (631981)": "631981",
    "TDC - LUIZ": "739278", "TDC - CHAGAS": "199320", "TDC - RAYZA": "904093",
    "TDC - ZÉ FRANCI": "547719", "TDC - RENATO": "612251", "TDC - JOAO NETO": "156124",
    "TDC - SEBASTIAO": "591424", "TDC - PIMENTEL": "643092", "TDC - ALANKEVE": "645389",
    "TDC - ALESSANDR": "711004", "TDC - J SOUSA": "670529", "TDC - LEANDRO": "670510",
    "TDC - MOREIRA": "672033", "TDC - MELO": "716014", "TDC - WANDERSON": "890634",
    "G1 - JOÃO VITO": "896493", "TDC - ELANO": "896817", "TDC - VANDO": "897904",
    "G5 - VITOR SIL": "899230", "TDC - THAYRON": "899181", "TDC - LEONARD E": "900208",
    "TDC - JAIRO H.": "900211", "TDC - HERNANDES": "900218", "TDC - CAUA": "899084",
    "TDC - LUIZ F.": "900386", "G1 - WILLIAM": "900645", "TDC - GIVAGO": "780910",
    "TDC - RUAN EST.": "900817", "TDC - CAVALCANT": "900820", "TDC - VITOR G.": "900818",
    "TDC - AMANDA": "900758", "TDC - ELLEN": "900759", "IDC - MARCELO": "493350",
    "IDC - UBIRATAN": "520217", "IDC - RAILSON": "583740", "IDC - EDUARDO": "873977",
    "IDC - FELIPE NU": "898243", "IDC - JR ALENCA": "878985", "IDC - BOSCO": "235253",
    "IDC - LUCIANO": "900552", "IDC - ITALO": "731668", "IDC - DANIEL G.": "898252",
    "IDC - HUGO": "898246", "IDC - BISMARCK": "768804", "IDC - IAGO": "900635",
    "IDC - ALLAN": "886017", "IDC - TAMYRIS": "898670", "IDC - JOSE": "498734",
    "IDC - MARCOS P.": "585742", "IDC - BIANCA": "900549", "IDC - PEDRO H.": "893137",
    "IDC - WALTER": "865837", "IDC - BRUNO F.": "741060", "IDC - PEDRO CPO": "900858",
    "IDC - VALDERICO": "291099", "IDC - CLAUDIO": "745251", "IDC - MANO": "758370",
    "TDC - WELLINGTO": "901486", "TDC - CAUA (901455)": "901455", "G2 - BRUNO": "901384",
    "IDC - MARINALDO": "007", "IDC - NALDO": "415723", "IDC - FALISSON": "901251",
    "IDC - GUSTAVO": "009", "IDC - FREITAS": "840718", "IDC - JACK": "010", "IDC - JOEL": "008",
    "TDC - GABRIEL (902067)": "902067", "G4 - KELVEN": "902094", "TDC - WALLYSON": "902092",
    "PDC - STENIO": "902773", "PDC - WELLITON": "564966", "PDC - FERNANDES": "550418",
    "TDC - JUAN WMS": "905004", "TDC - GABRIELLY": "904931", "TDC - VILAR": "696218",
    "IDC - LUANA": "902120", "TDC - RHYLDSON": "904837", "TDC - PAULO R": "905183",
    "G5 - ANDERSON.": "905283", "PDC - HENRIQUE": "905564", "G5 - FRANCISCO": "905871",
    "DAG - MARCO": "904815", "DAG - ELIELSON": "903918", "DAG - DANIELA": "859613",
    "IDC - GUILHERME (901811)": "901811", "TDC- L.FERNANDO": "907330", "IDC - JEFFERSON": "902237",
    "PDC - JHONES": "899321", "PDC - ALDEIR": "902050", "G2 - ANDERSON": "902459",
    "IDC - CESAR": "903281", "TDC - RAILSON": "903674", "DPC - KAILES": "899037",
    "DPC - ANTONIO": "534722", "DPC - EVANIO": "318345", "DPC - ERNANY": "526134",
    "DPC - JONATHA": "752339", "TDC - JEZIEL": "904936", "TDC - RONALDO": "905001",
    "TDC - JOSE": "905112", "DAG - MURILO": "805580", "PDC - PAULO": "906138",
    "G4 - ALVES": "906173", "DPC - LAILSON": "906118", "IDC - CARLOS": "905935",
    "TDC - SAMUEL": "867080", "TDC - KERLLON": "899805", "TDC - DHEYME": "763543",
    "TDC - NATYELLE": "899696", "TDC - JEFFERSON": "896898", "IDC - OLIVEIRA": "172642",
    "DAG - GUILHERME": "907407", "G9 - ITALO": "902443", "G9 - LIMARCOS": "902460",
    "TDC - MAURICIO": "903404", "G4 - EDUARDO": "903410", "G13 - EVANYLSON": "903399",
    "TDC - VIVEROS": "900894", "G2 - PAULO DAMA": "903958", "G2 - RUBENS": "903957",
    "DPC - JOÃO D DE": "209473", "IDC - TOIN": "904062", "IDC - RITHELLY": "012",
    "FLD - ANDERSON": "901826", "DAG - ODAIR": "888753", "DAG - VITÓRIA": "902192",
    "PDC - EMERSON": "906135", "TDC - EUDES": "906636", "DPC - LUIS": "906224",
    "TDC - JOÃO": "906740", "TDC - IKARO": "906097", "TDC - CASSIO ES": "660191",
    "IDC - RAMON": "899761", "IDC - RICARDO": "898663", "IDC - TORRES": "899075",
    "TDC - ROCHA": "901401", "IDC - HENRIQUE": "901613", "DAG - MARCOS": "907410",
    "IDC - MARCIA": "901785", "TDC - ALISSON": "903391", "G14 - JEFFERSON": "903392",
    "TDC - REGIS": "903008", "TDC - EVERTON": "903423", "G1 - CARLOS": "903956",
    "TDC - DIONE": "549703", "TDC - DIEGO OTE": "904942", "DAG - RONAN": "836800",
    "G7 - RAYFRAN": "906165", "FLD - vinicius": "906893", "TDC - DANIEL C": "900123",
    "DPC - CESAR": "895466", "DAG - RAY": "907413", "IDC - ORLEANS": "901947",
    "IDC - RAQUEL AP": "901852", "IDC - ARTUR (902253)": "902253", "G7 - JEANDERSO": "901454",
    "IDC - ALISON": "825573", "PDC - ALLAN": "875546", "TDC - LIDIANE": "540986",
    "PDC - JAIR": "703826", "IDC - RAFAEL VI": "905151", "DPC - MARCIEL": "659290",
    "IDC - HIGOR": "905520", "IDC - DANIEL SA": "905521", "IDC - JOAO VICT": "905849",
    "PDC - TIAGO": "906012", "DAG - CARLOS": "882038", "DAG - JOÃO": "905952",
    "DTI - LEANDRO": "580848", "TDC - DIEGO": "899070", "TDC - FEITOSA": "549550",
    "DAG - PIETRO": "907418", "IDC - JULIO": "902869", "IDC - JOÃO": "903552",
    "TDC - DIVINO": "70970", "TDC - ANTONIO": "901369", "G2 - LEONIS": "837865",
    "FLD - JARDEL": "759929", "FLD - DIUAN": "901825", "FLD - MOISÉS": "874540",
    "FLD - DAVID": "799041", "DAG - ITALO": "897779", "DAG - VICENTE": "409235",
    "FLD - MARCOS": "905953", "TDC - ANDRE (898188)": "898188", "TDC - CAIO PAIV": "902066",
    "IDC - KEMYLYN": "900636", "TDC - MICAEL": "902441", "G17 - HYAGO": "902438",
    "PDC - JANIO": "742422", "PDC - DOUGLAS": "902898", "G7 - HELILSON": "903692",
    "TDC - EDUARDA": "903928", "PDC - MARCOS": "900887", "PDC - RICARDO": "904772",
    "DPC - EDUARDO": "901442", "G2 - WESLLEN": "905499", "G1 - SILVA": "905747",
    "G7 - CLAUDIO (906716)": "906716", "PDC - DIEGO": "906771", "G2 - GAUDINO": "907040",
    "DAG - VICTOR": "907414", "IDC - TIM MAIA": "011", "TDC - JHONATA": "902170",
    "PDC - JUNIOR": "508853", "DPC - LUCIVALDO": "749265", "DPC - AGENILSON": "794384",
    "DPC - AGUINEL": "313602", "TDC - ROMULO": "904937", "IDC - GISELLY": "905337",
    "TDC - EDUARDO": "905477", "G9 - DENIS": "905498", "TDC - ALMIR": "905483",
    "FLD - JAIRO": "472425", "FLD - JEFINHO": "658812", "TDC - SCO OSVAL": "902748",
    "TDC - JONATHAS": "897236", "TDC - JOSE OTE": "896844", "TDC - HENRIQUE (899535)": "899535",
    "DAG - KAUAN": "907416",
    "TDC - RELATÓRIO": "", "TDC - TI-INFRA": "", "TDC - FC J. HEN": "",
    "TDC - SCO-COMPR": "", "TDC - SCO/PEDID": "", "TI - DILIS": "",
    "Brito": "", "TDC - EDINARDO": "", "IDC - THALIS": "",
    "DGO - AUDITOR": "", "IDC - ARTUR": "", "IDC - CELIAS": "",
    "TDC - EUGENIO": "", "IDC - GUILHERME": "", "IDC - JOAO VICT": "905849",
}


def fetch(table):
    """Busca os registros mantendo a ordenação usada pela versão anterior."""
    try:
        registros = []
        inicio = 0
        tamanho_pagina = 1000

        while True:
            consulta = (
                supabase.table(table)
                .select("*")
                .order("created_at", desc=True)
                .range(inicio, inicio + tamanho_pagina - 1)
            )
            resultado = consulta.execute()
            pagina = resultado.data or []
            registros.extend(pagina)

            if len(pagina) < tamanho_pagina:
                break

            inicio += tamanho_pagina

        return pd.DataFrame(registros)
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
                pd.DataFrame({"INFORMAÇÃO": ["Sem registros"]}).to_excel(
                    writer, sheet_name=safe, index=False
                )
            else:
                export = df.drop(
                    columns=["id", "created_at", "updated_at"],
                    errors="ignore",
                )
                export.to_excel(writer, sheet_name=safe, index=False)
    output.seek(0)
    return output.getvalue()


def show_table(df, labels=None):
    if df.empty:
        st.info("Nenhum registro cadastrado.")
        return

    view = df.drop(
        columns=["id", "created_at", "updated_at"],
        errors="ignore",
    ).copy()

    if labels:
        view = view.rename(columns=labels)

    st.dataframe(view, use_container_width=True, hide_index=True)


def required_text(label, key, default=""):
    return st.text_input(label, value=str(default or ""), key=key)


def sincronizar_matricula(usuario_key, matricula_key):
    usuario_atual = st.session_state.get(usuario_key, "")
    st.session_state[matricula_key] = USUARIOS_MATRICULAS.get(usuario_atual, "")


def atualizar_dados_pelo_serial(serial_key, modelo_key, fabricante_key, numero_key=None):
    serial_atual = str(st.session_state.get(serial_key, "")).strip().upper()
    modelo = SERIAL_MODELO.get(serial_atual, "")
    st.session_state[modelo_key] = modelo
    st.session_state[fabricante_key] = modelo
    if numero_key:
        # Ao trocar o serial, atualiza o número correspondente ou limpa o campo
        # quando se trata de um serial fora da lista fixa.
        st.session_state[numero_key] = SERIAL_NUMERO_COLETOR.get(serial_atual, "")


def atualizar_modelo_pelo_serial(serial_key, modelo_key):
    serial_atual = str(st.session_state.get(serial_key, "")).strip().upper()
    st.session_state[modelo_key] = SERIAL_MODELO.get(serial_atual, "")


def lista_seriais_cadastrados():
    seriais = set(SERIAL_MODELO)
    for tabela in ("coletores", "avariados"):
        dados = fetch(tabela)
        if not dados.empty and "serial" in dados.columns:
            seriais.update(str(v).strip().upper() for v in dados["serial"].dropna() if str(v).strip())
    return sorted(seriais)


def campo_serial(label, key_prefix, coluna=None, atual="", dentro_formulario=False, modelo_key=None, fabricante_key=None, numero_key=None):
    local = coluna if coluna is not None else st
    opcoes_key = f"{key_prefix}_seriais_opcoes"
    if opcoes_key not in st.session_state:
        st.session_state[opcoes_key] = lista_seriais_cadastrados()
    opcoes = list(st.session_state[opcoes_key])
    if atual and atual.upper() not in opcoes:
        opcoes.append(atual.upper())
    opcoes = [""] + sorted(set(opcoes))
    key = f"{key_prefix}_serial"
    pending_key = f"{key}_pending"
    if pending_key in st.session_state:
        st.session_state[key] = st.session_state.pop(pending_key)
    kwargs = {}
    if not dentro_formulario:
        if fabricante_key:
            kwargs = {
                "on_change": atualizar_dados_pelo_serial,
                "args": (key, modelo_key or f"{key_prefix}_modelo_select", fabricante_key, numero_key),
            }
        else:
            kwargs = {"on_change": atualizar_modelo_pelo_serial, "args": (key, modelo_key or f"{key_prefix}_modelo_select")}

    linha = local.columns([6, 1, 1])
    escolhido = linha[0].selectbox(
        label, opcoes,
        index=opcoes.index(atual.upper()) if atual and atual.upper() in opcoes else 0,
        key=key, **kwargs
    )
    add_key = f"{key_prefix}_serial_show_add"
    del_key = f"{key_prefix}_serial_show_delete"
    if not dentro_formulario:
        if linha[1].button("＋", key=f"{key_prefix}_serial_add_toggle", help="Adicionar serial"):
            st.session_state[add_key] = not st.session_state.get(add_key, False)
            st.session_state[del_key] = False
            st.rerun()
        if linha[2].button("−", key=f"{key_prefix}_serial_del_toggle", help="Excluir serial personalizado"):
            st.session_state[del_key] = not st.session_state.get(del_key, False)
            st.session_state[add_key] = False
            st.rerun()

    if st.session_state.get(add_key, False):
        c_add, c_btn = local.columns([4, 1])
        novo = c_add.text_input("Novo SERIAL", key=f"{key_prefix}_serial_novo").strip().upper()
        if c_btn.button("Salvar", key=f"{key_prefix}_serial_add_save"):
            if not novo:
                local.warning("Informe um serial.")
            elif novo in SERIAL_MODELO or novo in lista_seriais_cadastrados():
                local.warning("Esse serial já está cadastrado ou faz parte da lista fixa.")
            else:
                st.session_state[opcoes_key] = sorted(set(st.session_state[opcoes_key] + [novo]))
                st.session_state[pending_key] = novo
                if numero_key:
                    st.session_state[numero_key] = ""
                st.session_state[add_key] = False
                st.rerun()

    if st.session_state.get(del_key, False):
        cadastrados = set(lista_seriais_cadastrados())
        removiveis = [v for v in st.session_state[opcoes_key] if v and v not in SERIAL_MODELO and v not in cadastrados]
        if removiveis:
            c_del, c_btn = local.columns([4, 1])
            excluir = c_del.selectbox("Serial personalizado para excluir", removiveis, key=f"{key_prefix}_serial_excluir_sel")
            if c_btn.button("Excluir", key=f"{key_prefix}_serial_excluir"):
                st.session_state[opcoes_key] = [v for v in st.session_state[opcoes_key] if v != excluir]
                if st.session_state.get(key) == excluir:
                    st.session_state[pending_key] = ""
                st.session_state[del_key] = False
                st.rerun()
        else:
            local.info("Não há seriais personalizados disponíveis. Seriais fixos e seriais já cadastrados no banco são protegidos.")

    return escolhido


def campo_usuario(label, key_prefix, coluna=None, atual="", dentro_formulario=False, matricula_key=None):
    local = coluna if coluna is not None else st
    personalizados_key = "usuarios_personalizados"
    if personalizados_key not in st.session_state:
        st.session_state[personalizados_key] = []
    usuarios_personalizados = st.session_state[personalizados_key]
    opcoes = [""] + sorted(set(USUARIOS_MATRICULAS) | set(usuarios_personalizados) | ({atual} if atual else set()))
    select_key = f"{key_prefix}_usuario_sel"
    pending_key = f"{select_key}_pending"
    if pending_key in st.session_state:
        st.session_state[select_key] = st.session_state.pop(pending_key)
    linha = local.columns([6, 1, 1])
    escolhido = linha[0].selectbox(
        label, opcoes, index=opcoes.index(atual) if atual in opcoes else 0,
        key=select_key,
        on_change=sincronizar_matricula if matricula_key and not dentro_formulario else None,
        args=(select_key, matricula_key) if matricula_key and not dentro_formulario else None,
    )
    add_key = f"{key_prefix}_usuario_show_add"
    del_key = f"{key_prefix}_usuario_show_delete"
    if not dentro_formulario:
        if linha[1].button("＋", key=f"{key_prefix}_usuario_add_toggle", help="Adicionar usuário"):
            st.session_state[add_key] = not st.session_state.get(add_key, False)
            st.session_state[del_key] = False
            st.rerun()
        if linha[2].button("−", key=f"{key_prefix}_usuario_del_toggle", help="Excluir usuário personalizado"):
            st.session_state[del_key] = not st.session_state.get(del_key, False)
            st.session_state[add_key] = False
            st.rerun()

    if st.session_state.get(add_key, False):
        c_add, c_btn = local.columns([4, 1])
        novo = c_add.text_input("Novo usuário", key=f"{key_prefix}_usuario_novo").strip()
        if c_btn.button("Salvar", key=f"{key_prefix}_usuario_add"):
            if novo and novo not in USUARIOS_MATRICULAS and novo not in st.session_state[personalizados_key]:
                st.session_state[personalizados_key].append(novo)
                st.session_state[pending_key] = novo
                st.session_state[add_key] = False
                st.rerun()
            elif novo:
                local.warning("Esse usuário já está cadastrado.")
            else:
                local.warning("Informe o nome do usuário.")

    if st.session_state.get(del_key, False):
        removiveis = [v for v in st.session_state[personalizados_key] if v != atual]
        if removiveis:
            c_del, c_btn = local.columns([4, 1])
            excluir = c_del.selectbox("Usuário personalizado para excluir", removiveis, key=f"{key_prefix}_usuario_delete_select")
            if c_btn.button("Excluir", key=f"{key_prefix}_usuario_delete"):
                st.session_state[personalizados_key] = [v for v in st.session_state[personalizados_key] if v != excluir]
                if st.session_state.get(select_key) == excluir:
                    st.session_state[pending_key] = ""
                st.session_state[del_key] = False
                st.rerun()
        else:
            local.info("Não há usuários personalizados disponíveis para excluir. A lista padrão é preservada.")
    return escolhido


def collector_form(existing=None, key_prefix="new"):
    is_new = existing is None
    if existing is None:
        existing = {}
    elif isinstance(existing, pd.Series):
        existing = existing.to_dict()
    elif isinstance(existing, pd.DataFrame):
        existing = existing.iloc[0].to_dict() if not existing.empty else {}

    st.caption("Preencha os dados do equipamento. Os campos com lista permitem adicionar novas opções.")
    c1, c2, c3 = st.columns(3)

    serial_default = str(existing.get("serial") or "").strip().upper()
    serial = campo_serial(
        "SERIAL", key_prefix, c1, serial_default,
        modelo_key=f"{key_prefix}_modelo_select",
        fabricante_key=f"{key_prefix}_fabricante_select",
        numero_key=f"{key_prefix}_numero_coletor",
    )

    situacao_opcoes = ["CADASTRADO", "EM USO", "AVARIADO", "BAIXADO"]
    # Para registros antigos sem situação, manter o comportamento anterior: EM USO.
    # CADASTRADO fica reservado aos equipamentos novos ainda sem responsável/setor.
    situacao_padrao = "CADASTRADO" if is_new else "EM USO"
    situacao_atual = str(existing.get("situacao") or situacao_padrao).upper()
    situacao = c2.selectbox(
        "SITUAÇÃO",
        situacao_opcoes,
        index=situacao_opcoes.index(situacao_atual)
        if situacao_atual in situacao_opcoes else 0,
        key=f"{key_prefix}_situacao",
    )

    # Usuário e matrícula ficam sincronizados pelo cadastro fornecido.
    current_user = str(existing.get("usuario_novo") or "")
    usuario = campo_usuario("USUÁRIO / RESPONSÁVEL", key_prefix, c3, current_user, matricula_key=f"{key_prefix}_matricula")
    matricula_auto = USUARIOS_MATRICULAS.get(usuario, str(existing.get("matricula") or ""))
    matricula = c3.text_input("MATRÍCULA", value=matricula_auto, key=f"{key_prefix}_matricula", disabled=bool(matricula_auto))
    usuario_antigo = campo_usuario(
        "USUÁRIO ANTIGO / RESPONSÁVEL (OPCIONAL)",
        f"{key_prefix}_antigo",
        c3,
        str(existing.get("usuario_antigo") or ""),
    )

    def select_add(label, options, field, col, current=""):
        state_key = f"{key_prefix}_{field}_options"
        if state_key not in st.session_state:
            st.session_state[state_key] = list(options)
        if current and current not in st.session_state[state_key]:
            st.session_state[state_key].append(current)
        opts = st.session_state[state_key]
        select_key = f"{key_prefix}_{field}_select"
        pending_key = f"{select_key}_pending"
        if pending_key in st.session_state:
            st.session_state[select_key] = st.session_state.pop(pending_key)
        linha = col.columns([6, 1, 1])
        chosen = linha[0].selectbox(
            label, opts,
            index=opts.index(current) if current in opts else 0,
            key=select_key,
        )
        add_key = f"{key_prefix}_{field}_show_add"
        del_key = f"{key_prefix}_{field}_show_delete"
        if linha[1].button("＋", key=f"{key_prefix}_{field}_add_toggle", help=f"Adicionar {label.lower()}"):
            st.session_state[add_key] = not st.session_state.get(add_key, False)
            st.session_state[del_key] = False
            st.rerun()
        if linha[2].button("−", key=f"{key_prefix}_{field}_del_toggle", help=f"Excluir {label.lower()} personalizada"):
            st.session_state[del_key] = not st.session_state.get(del_key, False)
            st.session_state[add_key] = False
            st.rerun()

        if st.session_state.get(add_key, False):
            c_add, c_btn = col.columns([4, 1])
            custom = c_add.text_input(f"Novo {label.lower()}", key=f"{key_prefix}_{field}_custom")
            if c_btn.button("Salvar", key=f"{key_prefix}_{field}_add_save"):
                value = custom.strip().upper()
                if value and value not in st.session_state[state_key]:
                    st.session_state[state_key].append(value)
                    st.session_state[pending_key] = value
                    st.session_state[add_key] = False
                    st.rerun()
                elif value:
                    col.warning("Essa opção já existe na lista.")
                else:
                    col.warning("Informe um valor.")

        if st.session_state.get(del_key, False):
            removiveis = [v for v in st.session_state[state_key] if v != current and v not in options]
            if removiveis:
                c_del, c_btn = col.columns([4, 1])
                excluir = c_del.selectbox(f"{label} personalizada para excluir", removiveis, key=f"{key_prefix}_{field}_delete_select")
                if c_btn.button("Excluir", key=f"{key_prefix}_{field}_delete"):
                    st.session_state[state_key] = [v for v in st.session_state[state_key] if v != excluir]
                    if st.session_state.get(select_key) == excluir:
                        st.session_state[pending_key] = ""
                    st.session_state[del_key] = False
                    st.rerun()
            else:
                col.info("Não há opções personalizadas disponíveis para excluir. As opções padrão são preservadas.")
        return chosen


    c1, c2, c3 = st.columns(3)
    funcao = select_add("FUNÇÃO", FUNCOES_PADRAO, "funcao", c1, str(existing.get("funcao") or ""))
    setor = select_add("GALPÃO / SETOR", GALPOES_PADRAO, "galpao_setor", c2, str(existing.get("galpao_setor") or ""))
    pdv = c3.text_input("PDV", value=str(existing.get("pdv") or ""), key=f"{key_prefix}_pdv")

    c1, c2, c3 = st.columns(3)
    modelo_sugerido = SERIAL_MODELO.get(serial.strip().upper(), str(existing.get("modelo") or "").upper())
    modelo = select_add("MODELO", MODELOS_PADRAO, "modelo", c1, modelo_sugerido)
    if serial.strip().upper() in SERIAL_MODELO:
        modelo = SERIAL_MODELO[serial.strip().upper()]
        c1.info(f"Modelo identificado pelo serial: {modelo}")
    finalidade = select_add("FINALIDADE", FINALIDADES_PADRAO, "finalidade", c2, str(existing.get("finalidade") or ""))
    fabricante_sugerido = SERIAL_MODELO.get(serial.strip().upper(), str(existing.get("fabricante") or "").upper())
    fabricante = select_add("FABRICANTE", FABRICANTES_PADRAO, "fabricante", c3, fabricante_sugerido)
    if serial.strip().upper() in SERIAL_MODELO:
        fabricante = SERIAL_MODELO[serial.strip().upper()]
        c3.info(f"Fabricante identificado pelo serial: {fabricante}")

    c1, c2, c3 = st.columns(3)
    numero_key = f"{key_prefix}_numero_coletor"
    numero_vinculado = SERIAL_NUMERO_COLETOR.get(serial.strip().upper(), "")
    numero_default = numero_vinculado or str(existing.get("numero_coletor") or "")
    if numero_key not in st.session_state:
        st.session_state[numero_key] = numero_default
    elif numero_vinculado:
        # Para os 50 seriais da lista, o número oficial não pode ser alterado manualmente.
        st.session_state[numero_key] = numero_vinculado
    numero = c1.text_input(
        "NÚMERO DO COLETOR",
        key=numero_key,
        disabled=bool(numero_vinculado),
        help="Preenchido automaticamente pelo serial para todos os coletores mapeados."
        if numero_vinculado else "Informe o número patrimonial do coletor.",
    )
    fornecedor = c2.text_input("FORNECEDOR", value=str(existing.get("fornecedor") or ""), key=f"{key_prefix}_fornecedor")
    raw_date = existing.get("data_compra")
    try:
        compra_default = date.fromisoformat(str(raw_date)[:10]) if raw_date else date.today()
    except Exception:
        compra_default = date.today()
    compra = c3.date_input("DATA DA COMPRA", value=compra_default, key=f"{key_prefix}_data_compra")

    c1, c2 = st.columns(2)
    nota = c1.text_input("NOTA FISCAL", value=str(existing.get("nota_fiscal") or ""), key=f"{key_prefix}_nota_fiscal")
    detalhes = c2.text_area("DETALHES", value=str(existing.get("detalhes") or ""), key=f"{key_prefix}_detalhes")

    b1, b2 = st.columns(2)
    submitted = b1.button("ATUALIZAR COLETOR" if not is_new else "CADASTRAR COLETOR", type="primary", use_container_width=True, key=f"{key_prefix}_save")

    if submitted:
        values = {
            "serial": serial.strip(), "situacao": situacao, "usuario_novo": usuario,
            "matricula": matricula.strip(), "usuario_antigo": usuario_antigo.strip() or None,
            "funcao": funcao, "galpao_setor": setor.strip(),
            "pdv": pdv.strip().upper(), "modelo": modelo, "fabricante": fabricante.strip(),
            "numero_coletor": SERIAL_NUMERO_COLETOR.get(serial.strip().upper(), numero.strip()), "finalidade": finalidade,
            "fornecedor": fornecedor.strip(), "data_compra": compra.isoformat(),
            "nota_fiscal": nota.strip(), "status": situacao, "detalhes": detalhes.strip(),
        }
        required = ["serial", "situacao", "usuario_novo", "matricula", "funcao", "galpao_setor", "pdv", "modelo", "finalidade"]
        missing = [COLLECTOR_LABELS.get(f, f) for f in required if not str(values.get(f, "")).strip()]
        if missing:
            st.error("Preencha os campos obrigatórios: " + ", ".join(missing))
        else:
            # O serial conhecido determina modelo e fabricante.
            modelo_identificado = SERIAL_MODELO.get(values["serial"].upper())
            if modelo_identificado:
                values["modelo"] = modelo_identificado
                values["fabricante"] = modelo_identificado
            try:
                registros_existentes = (
                    supabase.table("coletores")
                    .select("id, serial, numero_coletor")
                    .execute()
                ).data or []
                id_atual = existing.get("id")
                for registro_existente in registros_existentes:
                    if id_atual is not None and str(registro_existente.get("id")) == str(id_atual):
                        continue
                    serial_existente = str(registro_existente.get("serial") or "").strip().upper()
                    numero_existente = str(registro_existente.get("numero_coletor") or "").strip()
                    if serial_existente and serial_existente == values["serial"].upper():
                        st.error("Esse serial já está cadastrado em outro coletor.")
                        return
                    if values["numero_coletor"] and numero_existente == values["numero_coletor"]:
                        st.error("Esse número de coletor já está vinculado a outro equipamento.")
                        return
                save_record("coletores", values, existing.get("id"))
                st.success("Coletor salvo com sucesso.")
                st.rerun()
            except Exception as e:
                st.error(f"Não foi possível salvar. Confira se as novas colunas PDV e MATRÍCULA já foram criadas no Supabase. Detalhe: {e}")


def pagina_cadastro_ferramentas():
    st.title("Cadastro de Ferramentas")
    st.caption(
        "Cadastre somente a identificação do equipamento. Depois, ele ficará "
        "disponível na aba Coletores para receber usuário, matrícula, setor e função."
    )

    serial_key = "novo_equip_serial"
    modelo_key = "novo_equip_modelo"
    fabricante_key = "novo_equip_fabricante"
    numero_key = "novo_equip_numero"

    # Inicializa os campos para permitir preenchimento automático pelo serial.
    for chave in (modelo_key, fabricante_key, numero_key):
        if chave not in st.session_state:
            st.session_state[chave] = ""

    c1, c2 = st.columns(2)
    with c1:
        serial = st.text_input(
            "SERIAL",
            key=serial_key,
            on_change=atualizar_dados_pelo_serial,
            args=(serial_key, modelo_key, fabricante_key, numero_key),
            help="Ao sair deste campo, o sistema identifica os seriais da lista e preenche os dados.",
        )
        modelo = st.text_input("MODELO", key=modelo_key)
    with c2:
        fabricante = st.text_input("FABRICANTE", key=fabricante_key)
        numero = st.text_input("NÚMERO DO COLETOR", key=numero_key)

    serial_normalizado = str(serial or "").strip().upper()
    if serial_normalizado in SERIAL_MODELO:
        st.info(
            f"Serial identificado: {SERIAL_MODELO[serial_normalizado]}. "
            "Modelo, fabricante e número do coletor são preenchidos automaticamente."
        )

    if st.button(
        "CADASTRAR EQUIPAMENTO",
        type="primary",
        use_container_width=True,
        key="salvar_novo_equipamento",
    ):
        modelo_final = SERIAL_MODELO.get(serial_normalizado, str(modelo or "").strip().upper())
        fabricante_final = SERIAL_MODELO.get(serial_normalizado, str(fabricante or "").strip().upper())
        numero_final = SERIAL_NUMERO_COLETOR.get(serial_normalizado, str(numero or "").strip())

        faltando = []
        if not serial_normalizado:
            faltando.append("SERIAL")
        if not modelo_final:
            faltando.append("MODELO")
        if not fabricante_final:
            faltando.append("FABRICANTE")
        if not numero_final:
            faltando.append("NÚMERO DO COLETOR")

        if faltando:
            st.error("Preencha os campos obrigatórios: " + ", ".join(faltando))
        else:
            try:
                existentes_df = fetch("coletores")
                existentes = existentes_df.to_dict("records") if not existentes_df.empty else []
                duplicado = any(
                    str(item.get("serial") or "").strip().upper() == serial_normalizado
                    for item in existentes
                )
                if duplicado:
                    st.error("Esse serial já está cadastrado na aba Coletores.")
                else:
                    # Inserção limitada aos quatro campos solicitados.
                    payload = {
                        "serial": serial_normalizado,
                        # A coluna situacao é NOT NULL no Supabase.
                        # O novo equipamento fica cadastrado, mas ainda não está em uso.
                        "situacao": "CADASTRADO",
                        "modelo": modelo_final,
                        "fabricante": fabricante_final,
                        "numero_coletor": numero_final,
                    }
                    save_record("coletores", payload)
                    st.success(
                        "Equipamento cadastrado. Ele já está disponível na aba Coletores."
                    )
                    st.rerun()
            except Exception as e:
                st.error(f"Não foi possível cadastrar o equipamento: {e}")

    st.divider()
    st.subheader("Equipamentos cadastrados")
    equipamentos_df = fetch("coletores")
    if equipamentos_df.empty:
        st.info("Nenhum equipamento cadastrado.")
    else:
        # Exibe os equipamentos antigos e os cadastrados por esta aba.
        show_table(equipamentos_df, COLLECTOR_LABELS)
        seriais = equipamentos_df["serial"].fillna("").astype(str).str.strip()
        opcoes = sorted([v for v in seriais.unique().tolist() if v])
        if opcoes:
            serial_excluir = st.selectbox(
                "Selecione o SERIAL do equipamento que deseja excluir",
                opcoes,
                key="cadastro_ferramentas_serial_excluir",
            )
            if st.button(
                "EXCLUIR EQUIPAMENTO SELECIONADO",
                type="secondary",
                use_container_width=True,
                key="cadastro_ferramentas_excluir_serial",
            ):
                registros = equipamentos_df[
                    equipamentos_df["serial"].fillna("").astype(str).str.strip().str.upper()
                    == serial_excluir.strip().upper()
                ]
                if registros.empty:
                    st.error("Não foi possível localizar o equipamento selecionado.")
                else:
                    st.session_state["confirmar_exclusao_cadastro_ferramentas"] = serial_excluir
                    st.rerun()

            serial_pendente = st.session_state.get("confirmar_exclusao_cadastro_ferramentas")
            if serial_pendente:
                st.warning(
                    f"Confirma excluir o equipamento de serial {serial_pendente}? "
                    "O registro será removido da tabela Coletores."
                )
                confirmar, cancelar = st.columns(2)
                if confirmar.button("SIM, EXCLUIR", type="primary", key="confirmar_exclusao_ferramenta"):
                    try:
                        registros = equipamentos_df[
                            equipamentos_df["serial"].fillna("").astype(str).str.strip().str.upper()
                            == str(serial_pendente).strip().upper()
                        ]
                        for _, registro in registros.iterrows():
                            delete_record("coletores", registro["id"])
                        st.session_state.pop("confirmar_exclusao_cadastro_ferramentas", None)
                        st.success("Equipamento excluído.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao excluir equipamento: {e}")
                if cancelar.button("CANCELAR", key="cancelar_exclusao_ferramenta"):
                    st.session_state.pop("confirmar_exclusao_cadastro_ferramentas", None)
                    st.rerun()


def generic_crud(
    table,
    title,
    fields,
    labels,
    suggestions=None,
    pdv=False,
):
    st.title(title)
    df = fetch(table)

    with st.expander("➕ Novo registro", expanded=df.empty):
        with st.form(f"new_{table}", clear_on_submit=True):
            cols = st.columns(2)
            vals = {}

            for i, field in enumerate(fields):
                with cols[i % 2]:
                    if suggestions and field == "modelo":
                        selected_model = st.selectbox(
                            labels[field],
                            [""] + suggestions + ["Outro / digitar"],
                        )
                        if selected_model == "Outro / digitar":
                            vals[field] = st.text_input("Digite o modelo")
                        else:
                            vals[field] = selected_model

                    elif field == "quantidade":
                        vals[field] = st.number_input(
                            labels[field],
                            min_value=0,
                            step=1,
                            value=0,
                        )

                    elif field == "sucata":
                        vals[field] = st.selectbox(
                            labels[field],
                            ["", "SIM", "NÃO"],
                        )

                    elif field == "status":
                        vals[field] = st.selectbox(
                            labels[field],
                            ["EM MANUTENÇÃO", "REPARADO", "SUCATA"],
                        )

                    else:
                        vals[field] = st.text_input(labels[field])

            submitted = st.form_submit_button("Salvar", type="primary")

        if submitted:
            if pdv:
                vals["pdv"] = str(vals.get("pdv", "")).strip().upper()

            missing = [
                labels[f]
                for f in fields
                if str(vals.get(f, "")).strip() == ""
            ]

            if missing:
                st.error(
                    "Preencha os campos obrigatórios: "
                    + ", ".join(missing)
                )
            elif pdv and not re.fullmatch(
                r"[A-Z]{3}", vals.get("pdv", "")
            ):
                st.error(
                    "O PDV deve conter exatamente três letras "
                    "maiúsculas. Exemplo: TDC."
                )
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

        options = {
            f"{row.get(fields[0], 'Registro')} • {row.get('id')}": row
            for _, row in df.iterrows()
        }

        selected_key = st.selectbox(
            "Selecione um registro",
            list(options.keys()),
            key=f"edit_select_{table}",
        )
        row = options[selected_key]

        with st.form(f"edit_{table}"):
            vals = {}
            cols = st.columns(2)

            for i, field in enumerate(fields):
                with cols[i % 2]:
                    if field == "quantidade":
                        vals[field] = st.number_input(
                            labels[field],
                            min_value=0,
                            step=1,
                            value=int(row.get(field) or 0),
                            key=f"edit_{table}_{field}",
                        )

                    elif field == "sucata":
                        current = str(row.get(field) or "NÃO").upper()
                        vals[field] = st.selectbox(
                            labels[field],
                            ["SIM", "NÃO"],
                            index=0 if current == "SIM" else 1,
                            key=f"edit_{table}_{field}",
                        )

                    elif field == "status":
                        choices_status = ["EM MANUTENÇÃO", "REPARADO", "SUCATA", "REINTEGRADO"]
                        current_status = str(row.get(field) or "EM MANUTENÇÃO").upper()
                        vals[field] = st.selectbox(
                            labels[field],
                            choices_status,
                            index=choices_status.index(current_status)
                            if current_status in choices_status else 0,
                            key=f"edit_{table}_{field}",
                        )

                    else:
                        vals[field] = st.text_input(
                            labels[field],
                            value=str(row.get(field) or ""),
                            key=f"edit_{table}_{field}",
                        )

            c1, c2 = st.columns(2)
            update = c1.form_submit_button("Atualizar", type="primary")
            delete = c2.form_submit_button("Excluir")

        if update:
            if pdv:
                vals["pdv"] = str(vals.get("pdv", "")).strip().upper()

            missing = [
                labels[f]
                for f in fields
                if str(vals.get(f, "")).strip() == ""
            ]

            if missing:
                st.error(
                    "Preencha todos os campos: " + ", ".join(missing)
                )
            elif pdv and not re.fullmatch(
                r"[A-Z]{3}", vals.get("pdv", "")
            ):
                st.error(
                    "O PDV deve conter exatamente três letras maiúsculas."
                )
            else:
                try:
                    save_record(table, vals, row["id"])
                    st.success("Registro atualizado.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao atualizar: {e}")

        if delete:
            try:
                delete_record(table, row["id"])
                st.success("Registro excluído.")
                st.rerun()
            except Exception as e:
                st.error(f"Erro ao excluir: {e}")

    else:
        st.info("Nenhum registro cadastrado.")


def filter_em_uso(df, avariados_df=None):
    """Filtra coletores em uso e exclui seriais com avaria ainda não reintegrada."""
    if df.empty:
        return df

    status_columns = [col for col in ["status", "situacao"] if col in df.columns]
    if not status_columns:
        return df.iloc[0:0].copy()

    mask = pd.Series(False, index=df.index)
    for col in status_columns:
        valores = (
            df[col]
            .fillna("")
            .astype(str)
            .str.upper()
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )
        mask |= valores.eq("EM USO")
    result = df[mask].copy()

    if avariados_df is not None and not avariados_df.empty:
        if "serial" in result.columns and "serial" in avariados_df.columns:
            status = avariados_df.get(
                "status", pd.Series("EM MANUTENÇÃO", index=avariados_df.index)
            ).fillna("EM MANUTENÇÃO").astype(str).str.upper().str.strip()
            bloqueados = avariados_df.loc[
                status.isin(["EM MANUTENÇÃO", "REPARADO", "SUCATA"]),
                "serial",
            ].fillna("").astype(str).str.strip()
            bloqueados = set(x for x in bloqueados if x)
            result = result[
                ~result["serial"].fillna("").astype(str).str.strip().isin(bloqueados)
            ]

    return result.copy()


def render_bar_chart(df, x, y, horizontal=False, labels=None):
    fig = px.bar(
        df,
        x=x,
        y=y,
        orientation="h" if horizontal else "v",
        text="Quantidade" if "Quantidade" in df.columns else None,
        labels=labels or {},
    )

    if horizontal:
        fig.update_layout(
            yaxis={"categoryorder": "total ascending"},
            margin=dict(l=10, r=20, t=10, b=10),
        )
    else:
        fig.update_traces(textposition="outside")
        fig.update_layout(
            showlegend=False,
            margin=dict(l=10, r=20, t=20, b=10),
        )

    st.plotly_chart(fig, use_container_width=True)


def pagina_avariados():
    st.title("Avariados")
    st.caption("Acompanhe manutenção, reparo e baixa dos coletores pelo número de série.")

    with st.expander("➕ Registrar coletor avariado", expanded=False):
        c1, c2 = st.columns(2)
        with c1:
            serial = campo_serial("NÚMERO DE SÉRIE", "avaria", c1, modelo_key="avaria_modelo")
            modelo_sugerido_avaria = SERIAL_MODELO.get(str(serial).strip().upper(), "")
            modelo_key = "avaria_modelo"
            if modelo_key not in st.session_state:
                st.session_state[modelo_key] = modelo_sugerido_avaria
            modelo = c1.text_input("MODELO", key=modelo_key)
            if modelo_sugerido_avaria:
                c1.caption(f"Modelo identificado pelo serial: {modelo_sugerido_avaria}")
            setor = c1.text_input("SETOR ONDE ESTAVA", key="avaria_setor")
            usuario = campo_usuario("USUÁRIO", "avaria", c1, matricula_key="avaria_matricula")
        with c2:
            matricula_auto = USUARIOS_MATRICULAS.get(usuario, "")
            if matricula_auto and st.session_state.get("avaria_matricula") != matricula_auto:
                st.session_state["avaria_matricula"] = matricula_auto
            matricula = c2.text_input("MATRÍCULA DO USUÁRIO", key="avaria_matricula", disabled=bool(matricula_auto))
            defeito = c2.text_input("ONDE / QUAL DEFEITO", key="avaria_defeito")
            conserto = c2.selectbox("TEM CONSERTO (ATT)", ["", "SIM", "NÃO"], key="avaria_conserto")
            sucata = c2.selectbox("SUCATA", ["NÃO", "SIM"], key="avaria_sucata")
        observacao = st.text_area("OBSERVAÇÃO (COMO ACONTECEU)", key="avaria_observacao")
        salvar = st.button("Registrar avaria", type="primary", key="salvar_avaria")

        if salvar:
            if not serial.strip():
                st.error("Informe o número de série.")
            else:
                try:
                    modelo_final = SERIAL_MODELO.get(serial.strip().upper(), modelo.strip().upper())
                    payload = {
                        "serial": serial.strip().upper(),
                        "modelo": modelo_final,
                        "setor": setor.strip(),
                        "usuario": usuario.strip(),
                        "matricula_usuario": matricula.strip(),
                        "onde_defeito": defeito.strip(),
                        "tem_conserto_att": conserto,
                        "sucata": sucata,
                        "status": "SUCATA" if sucata == "SIM" else "EM MANUTENÇÃO",
                        "observacao": observacao.strip(),
                    }
                    cadastro = (
                        supabase.table("coletores")
                        .select("*")
                        .eq("serial", serial.strip())
                        .execute()
                    )
                    if not cadastro.data:
                        st.error("Esse SERIAL não foi encontrado na aba Coletores. Confira o número antes de registrar a avaria.")
                    else:
                        coletor_original = cadastro.data[0]
                        campos_status = {}
                        if "status" in coletor_original:
                            campos_status["status"] = "AVARIADO"
                        if "situacao" in coletor_original:
                            campos_status["situacao"] = "AVARIADO"
                        if not campos_status:
                            st.error("O cadastro desse coletor não possui coluna STATUS ou SITUAÇÃO para atualizar.")
                        else:
                            save_record("avariados", payload)
                            supabase.table("coletores").update(campos_status).eq("id", coletor_original["id"]).execute()
                            st.success("Avaria registrada. O coletor foi marcado como AVARIADO.")
                            st.rerun()
                except Exception as e:
                    st.error(f"Erro ao registrar avaria: {e}")

    avarias = fetch("avariados")
    if avarias.empty:
        st.info("Nenhum coletor avariado cadastrado.")
        return

    if "status" not in avarias.columns:
        st.error("A tabela avariados ainda precisa da coluna status. Execute o SQL informado antes de usar esta tela.")
        return

    status_series = avarias["status"].fillna("EM MANUTENÇÃO").astype(str).str.upper().str.strip()
    # A lista principal mostra apenas equipamentos ainda em manutenção ou sucata.
    ativos = avarias[status_series.isin(["EM MANUTENÇÃO", "SUCATA"])].copy()
    reparados = avarias[status_series.eq("REPARADO")].copy()

    st.subheader("Coletores avariados")
    if ativos.empty:
        st.info("Não há coletores aguardando manutenção nem registros de sucata.")
    else:
        show_table(ativos, AVARIADO_LABELS)
        st.markdown("**Atualizar situação do reparo**")
        opcoes = {
            f"{r.get('serial', 'SEM SERIAL')} — {r.get('modelo', '')} — {r.get('status', '')} (ID {r.get('id')})": r
            for _, r in ativos.iterrows()
        }
        selecionado = st.selectbox("Selecione a ocorrência", list(opcoes.keys()), key="seleciona_avaria")
        registro = opcoes[selecionado]
        status_atual = str(registro.get("status") or "EM MANUTENÇÃO").upper().strip()
        status_opcoes = ["EM MANUTENÇÃO", "REPARADO", "SUCATA"]
        with st.form(f"status_avaria_{registro['id']}"):
            novo_status = st.selectbox(
                "Status",
                status_opcoes,
                index=status_opcoes.index(status_atual) if status_atual in status_opcoes else 0,
            )
            salvar_status = st.form_submit_button("Salvar status")
        if salvar_status:
            try:
                save_record("avariados", {"status": novo_status}, registro["id"])
                if novo_status == "REPARADO":
                    st.success("Coletor marcado como REPARADO. Ele saiu da lista de avariados; o histórico foi mantido.")
                else:
                    st.success("Status atualizado. O histórico da avaria foi preservado.")
                st.rerun()
            except Exception as e:
                st.error(f"Erro ao atualizar status: {e}")

    # Reparados ficam fora da lista de avariados, mas aguardam reintegração manual.
    st.divider()
    st.subheader("Coletores reparados — aguardando retorno ao uso")
    if reparados.empty:
        st.info("Não há coletores reparados aguardando reintegração.")
    else:
        show_table(reparados, AVARIADO_LABELS)
        opcoes_reparados = {
            f"{r.get('serial', 'SEM SERIAL')} — {r.get('modelo', '')} (ID {r.get('id')})": r
            for _, r in reparados.iterrows()
        }
        escolhido_reparado = st.selectbox(
            "Selecione o coletor reparado para reintegrar",
            list(opcoes_reparados.keys()),
            key="seleciona_reparado_reintegracao",
        )
        registro = opcoes_reparados[escolhido_reparado]
        serial_reparado = str(registro.get("serial") or "").strip()
        try:
            resultado = supabase.table("coletores").select("*").eq("serial", serial_reparado).execute()
            coletores_encontrados = resultado.data or []
        except Exception as e:
            st.error(f"Erro ao localizar o coletor original: {e}")
            coletores_encontrados = []

        if not coletores_encontrados:
            st.warning("Não encontrei esse serial na tabela Coletores. Confira o número de série e cadastre o equipamento original antes do retorno.")
        else:
            coletor = coletores_encontrados[0]
            st.text_input("Número de série", value=serial_reparado, disabled=True)
            novo_setor = st.text_input("NOVO SETOR / GALPÃO", key=f"retorno_setor_{registro['id']}")
            novo_usuario = campo_usuario(
                "NOVO USUÁRIO / RESPONSÁVEL",
                f"retorno_{registro['id']}",
                matricula_key=f"retorno_matricula_{registro['id']}",
            )
            matricula_auto_retorno = USUARIOS_MATRICULAS.get(novo_usuario, "")
            matricula_retorno = st.text_input(
                "MATRÍCULA DO NOVO USUÁRIO",
                key=f"retorno_matricula_{registro['id']}",
                disabled=bool(matricula_auto_retorno),
            )
            nova_funcao = st.selectbox("FUNÇÃO", FUNCOES_PADRAO + ["ADICIONAR"], key=f"retorno_funcao_{registro['id']}")
            if nova_funcao == "ADICIONAR":
                nova_funcao = st.text_input("Nova função", key=f"retorno_nova_funcao_{registro['id']}")
            confirmar = st.button("Confirmar retorno para uso", type="primary", use_container_width=True, key=f"confirmar_retorno_{registro['id']}")

            if confirmar:
                if not novo_setor.strip() or not novo_usuario.strip():
                    st.error("Informe manualmente o novo setor e o novo responsável.")
                else:
                    try:
                        alteracoes = {}
                        if "status" in coletor:
                            alteracoes["status"] = "EM USO"
                        if "situacao" in coletor:
                            alteracoes["situacao"] = "EM USO"
                        if "galpao_setor" in coletor:
                            alteracoes["galpao_setor"] = novo_setor.strip()
                        if "usuario_novo" in coletor:
                            alteracoes["usuario_novo"] = novo_usuario.strip()
                        if "matricula" in coletor:
                            alteracoes["matricula"] = matricula_retorno.strip()
                        if "funcao" in coletor:
                            alteracoes["funcao"] = nova_funcao.strip()
                        if not alteracoes:
                            st.error("Não encontrei no cadastro do coletor os campos de status/situação para reativá-lo.")
                        elif not any(campo in alteracoes for campo in ["status", "situacao"]):
                            st.error("O cadastro original não possui campo status/situação. Não foi possível reativar o coletor.")
                        else:
                            supabase.table("coletores").update(alteracoes).eq("id", coletor["id"]).execute()
                            save_record("avariados", {"status": "REINTEGRADO"}, registro["id"])
                            st.success("Coletor retornou para uso. O registro da avaria foi mantido no histórico.")
                            st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao reintegrar coletor: {e}")


if page == "Dashboard":
    st.title("Dashboard • Controle de Coletores")

    coletores = fetch("coletores")
    pdvs = fetch("quantidade_pdv")
    modelos = fetch("quantidade_modelo")
    avariados = fetch("avariados")

    em_uso_df = filter_em_uso(coletores, avariados)
    total_em_uso = len(em_uso_df)
    if not avariados.empty and "status" in avariados.columns:
        total_avariados = int(avariados["status"].fillna("EM MANUTENÇÃO").astype(str).str.upper().str.strip().isin(["EM MANUTENÇÃO", "SUCATA"]).sum())
    else:
        total_avariados = len(avariados)

    total_modelos = 0
    if not modelos.empty and "quantidade" in modelos.columns:
        total_modelos = int(
            pd.to_numeric(
                modelos["quantidade"], errors="coerce"
            ).fillna(0).sum()
        )

    # Indicadores principais: removido o indicador "SUBSTITUIR".
    m1, m2, m3 = st.columns(3)
    m1.metric("COLETORES EM USO", total_em_uso)
    m2.metric("COLETORES AVARIADOS", total_avariados)
    m3.metric("QUANTIDADE TOTAL POR MODELO", total_modelos)

    st.divider()

    left, right = st.columns(2)

    with left:
        st.subheader("COLETORES EM USO POR FUNÇÃO")

        if not em_uso_df.empty and "funcao" in em_uso_df.columns:
            funcoes = (
                em_uso_df["funcao"]
                .fillna("")
                .astype(str)
                .str.strip()
            )
            funcoes = funcoes[funcoes != ""]

            if not funcoes.empty:
                chart_funcao = (
                    funcoes.value_counts()
                    .rename_axis("Função")
                    .reset_index(name="Quantidade")
                )
                fig_funcao = px.bar(
                    chart_funcao,
                    x="Quantidade",
                    y="Função",
                    orientation="h",
                    text="Quantidade",
                    labels={
                        "Função": "Função",
                        "Quantidade": "Coletores",
                    },
                )
                fig_funcao.update_layout(
                    yaxis={"categoryorder": "total ascending"},
                    margin=dict(l=10, r=20, t=10, b=10),
                )
                st.plotly_chart(
                    fig_funcao,
                    use_container_width=True,
                )
            else:
                st.info("Ainda não há funções cadastradas para coletores em uso.")
        else:
            st.info(
                "Não há coletores identificados como EM USO. "
                "Confira o campo SITUAÇÃO ou STATUS no cadastro."
            )

    with right:
        st.subheader("QUANTIDADE DE COLETORES POR PDV")

        if not pdvs.empty and {"pdv", "quantidade"}.issubset(pdvs.columns):
            pdv_chart = pdvs[["pdv", "quantidade"]].copy()
            pdv_chart["quantidade"] = pd.to_numeric(
                pdv_chart["quantidade"],
                errors="coerce",
            ).fillna(0)
            pdv_chart = (
                pdv_chart.groupby("pdv", as_index=False)["quantidade"]
                .sum()
                .rename(columns={"quantidade": "Quantidade"})
            )

            fig_pdv = px.bar(
                pdv_chart,
                x="Quantidade",
                y="pdv",
                orientation="h",
                text="Quantidade",
                labels={
                    "pdv": "PDV",
                    "Quantidade": "Coletores",
                },
            )
            fig_pdv.update_layout(
                yaxis={"categoryorder": "total ascending"},
                margin=dict(l=10, r=20, t=10, b=10),
            )
            st.plotly_chart(fig_pdv, use_container_width=True)
        else:
            st.info("Cadastre as quantidades por PDV para visualizar o gráfico.")

    st.subheader("QUANTIDADE DE COLETORES POR MODELO")

    if not modelos.empty and {"modelo", "quantidade"}.issubset(modelos.columns):
        modelo_chart = modelos[["modelo", "quantidade"]].copy()
        modelo_chart["quantidade"] = pd.to_numeric(
            modelo_chart["quantidade"],
            errors="coerce",
        ).fillna(0)
        modelo_chart = (
            modelo_chart.groupby("modelo", as_index=False)["quantidade"]
            .sum()
            .rename(columns={"quantidade": "Quantidade"})
        )

        fig_modelo = px.bar(
            modelo_chart,
            x="modelo",
            y="Quantidade",
            text="Quantidade",
            labels={
                "modelo": "Modelo",
                "Quantidade": "Coletores",
            },
        )
        fig_modelo.update_traces(textposition="outside")
        fig_modelo.update_layout(
            showlegend=False,
            margin=dict(l=10, r=20, t=20, b=10),
        )
        st.plotly_chart(fig_modelo, use_container_width=True)
    else:
        st.info("Cadastre as quantidades por modelo para visualizar o gráfico.")

    st.subheader("ÚLTIMOS COLETORES EM USO")
    show_table(em_uso_df.head(8), COLLECTOR_LABELS)


elif page == "Cadastro de Ferramentas":
    pagina_cadastro_ferramentas()


elif page == "Coletores":
    st.title("Coletores")
    st.caption(
        "Aqui permanecem todos os coletores que já estavam cadastrados. "
        "Use esta aba para consultar, atribuir responsável, matrícula, função, "
        "setor, PDV e finalidade, ou editar os registros existentes. "
        "Equipamentos novos devem ser incluídos em Cadastro de Ferramentas."
    )

    df = fetch("coletores")
    st.subheader("Coletores cadastrados")

    if not df.empty:
        q = st.text_input(
            "Pesquisar por serial, usuário, modelo, setor ou status",
            key="pesquisa_coletores",
        )
        filtered = df

        if q:
            mask = filtered.astype(str).apply(
                lambda col: col.str.contains(q, case=False, na=False)
            ).any(axis=1)
            filtered = filtered[mask]

        show_table(filtered, COLLECTOR_LABELS)
        st.markdown("**Editar dados operacionais do equipamento selecionado**")

        choices = {
            f"{row.get('serial')} — {row.get('modelo')} ({row.get('id')})": row
            for _, row in df.iterrows()
        }
        chosen = st.selectbox(
            "Selecione o equipamento",
            list(choices.keys()),
            key="seleciona_coletor_gerenciar",
        )
        selected = choices[chosen]

        with st.expander("Editar dados operacionais do equipamento selecionado"):
            collector_form(
                selected,
                key_prefix=f"edit_{selected['id']}",
            )
    else:
        st.info(
            "Não há equipamentos cadastrados nesta tabela. Os equipamentos novos "
            "devem ser incluídos pela aba Cadastro de Ferramentas."
        )


elif page == "Quantidade por PDV":
    generic_crud(
        "quantidade_pdv",
        "Quantidade usada em cada PDV",
        ["pdv", "quantidade"],
        {
            "pdv": "PDV (3 letras maiúsculas)",
            "quantidade": "QUANTIDADE",
        },
        pdv=True,
    )
    st.caption(
        "Exemplos válidos: TDC, PDC. "
        "O sistema converte a sigla para maiúsculas."
    )


elif page == "Quantidade por Modelo":
    generic_crud(
        "quantidade_modelo",
        "Quantidade geral por modelo",
        ["modelo", "quantidade"],
        {
            "modelo": "MODELO",
            "quantidade": "QUANTIDADE",
        },
        suggestions=SUGGESTED_MODELS,
    )


elif page == "Avariados":
    pagina_avariados()


elif page == "Exportações":
    st.title("Exportações para Excel")
    st.write("Escolha um módulo ou gere um relatório geral.")

    datasets = {
        "COLETORES": fetch("coletores"),
        "QUANTIDADE POR PDV": fetch("quantidade_pdv"),
        "QUANTIDADE POR MODELO": fetch("quantidade_modelo"),
        "AVARIADOS": fetch("avariados"),
    }

    module = st.selectbox(
        "Exportar módulo",
        list(datasets.keys()),
    )

    st.download_button(
        "📥 Baixar módulo selecionado (.xlsx)",
        data=excel_bytes({module: datasets[module]}),
        file_name=f"{module.lower().replace(' ', '_')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )

    st.divider()
    st.subheader("Relatório geral")

    st.download_button(
        "📊 Baixar todos os módulos em abas separadas",
        data=excel_bytes(datasets),
        file_name="relatorio_geral_coletores_tdc.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )

    combined = []
    for module_name, frame in datasets.items():
        if not frame.empty:
            temp = frame.drop(
                columns=["id", "created_at", "updated_at"],
                errors="ignore",
            ).copy()
            temp.insert(0, "MODULO", module_name)
            combined.append(temp)

    combined_df = (
        pd.concat(combined, ignore_index=True, sort=False)
        if combined
        else pd.DataFrame({"MODULO": ["Sem registros"]})
    )

    st.download_button(
        "📄 Baixar todos os módulos em uma única planilha",
        data=excel_bytes({"GERAL": combined_df}),
        file_name="todos_modulos_coletores_tdc.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )


st.sidebar.divider()
st.sidebar.caption("Controle de Coletores • TDC")
