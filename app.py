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
/* IDENTIDADE VISUAL — CENTRAL DE COLETORES TDC */
:root {
    --bg: #07111f;
    --panel: #101f33;
    --panel-soft: #142943;
    --line: #263f5d;
    --cyan: #20c7d9;
    --blue: #3987f6;
    --text: #edf5ff;
    --muted: #9db1c9;
}
.stApp {
    background:
        radial-gradient(ellipse at 12% 0%, rgba(32,199,217,.12), transparent 34%),
        radial-gradient(ellipse at 92% 8%, rgba(57,135,246,.12), transparent 30%),
        var(--bg);
    color: var(--text);
}
.block-container { padding-top: 1.8rem; padding-bottom: 2.5rem; max-width: 1600px; }
h1, h2, h3 { color: #f4f8ff; letter-spacing: -.025em; }
h1 { font-weight: 800; }
h2, h3 { font-weight: 700; }
p, label, .stMarkdown { color: #dce8f7; }
small, .small-note, [data-testid="stCaptionContainer"] { color: var(--muted) !important; }

/* Barra lateral com identidade de equipamentos e navegação */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #10243a 0%, #0b1728 100%);
    border-right: 1px solid #203b57;
}
[data-testid="stSidebar"] > div:first-child { padding-top: 1.4rem; }
[data-testid="stSidebar"] * { color: #eaf4ff; }
[data-testid="stSidebar"] h1 {
    font-size: 1.28rem;
    line-height: 1.35;
    font-weight: 850;
    color: #ffffff;
}
[data-testid="stSidebar"] [data-testid="stRadio"] > label {
    color: #8faecb !important;
    font-size: .72rem;
    font-weight: 800;
    letter-spacing: .12em;
}
[data-testid="stSidebar"] [role="radiogroup"] label {
    border: 1px solid transparent;
    border-radius: 10px;
    padding: .48rem .65rem;
    margin: .12rem 0;
    transition: .18s ease;
}
[data-testid="stSidebar"] [role="radiogroup"] label:hover {
    background: rgba(32,199,217,.10);
    border-color: rgba(32,199,217,.25);
}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
    background: linear-gradient(90deg, rgba(32,199,217,.20), rgba(57,135,246,.12));
    border-color: rgba(32,199,217,.42);
}

/* Indicadores e cartões */
div[data-testid="stMetric"] {
    background: linear-gradient(145deg, #142943, #0e1d30);
    border: 1px solid #2a4665;
    border-radius: 16px;
    padding: 18px 20px;
    box-shadow: 0 8px 24px rgba(0,0,0,.16);
}
div[data-testid="stMetric"] label {
    color: #a9bfd8 !important;
    font-size: .82rem;
    font-weight: 700;
}
div[data-testid="stMetric"] [data-testid="stMetricValue"] {
    color: #f5fbff;
    font-weight: 800;
}
div[data-testid="stForm"], [data-testid="stExpander"] {
    background: rgba(16,31,51,.88);
    border: 1px solid var(--line);
    border-radius: 15px;
}
div[data-testid="stForm"] { padding: 20px; }
[data-testid="stExpander"] summary { font-weight: 700; }

/* Campos */
.stTextInput input, .stNumberInput input, .stDateInput input,
.stTextArea textarea, [data-baseweb="select"] > div {
    background: #0b1a2c !important;
    color: #edf5ff !important;
    border-color: #35516f !important;
    border-radius: 9px !important;
}
input::placeholder, textarea::placeholder { color: #8299b4 !important; }
[data-baseweb="select"] svg { color: #b9d5ec !important; }

/* Botões e ações */
.stButton > button, .stDownloadButton > button,
[data-testid="stFormSubmitButton"] button {
    border-radius: 10px;
    border: 1px solid #355779;
    font-weight: 750;
    min-height: 2.55rem;
    transition: .18s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover {
    border-color: var(--cyan);
    color: #ffffff;
    transform: translateY(-1px);
    box-shadow: 0 5px 16px rgba(32,199,217,.12);
}
.stButton > button[kind="primary"],
[data-testid="stFormSubmitButton"] button[kind="primary"] {
    background: linear-gradient(100deg, #087f9d, #2563c7);
    border: 0;
    color: white;
}

/* Tabelas, gráficos e divisórias */
[data-testid="stDataFrame"], [data-testid="stTable"] {
    border: 1px solid #29435f;
    border-radius: 12px;
    overflow: hidden;
}
hr { border-color: #29435f; }
[data-testid="stPlotlyChart"] {
    background: rgba(16,31,51,.55);
    border: 1px solid #263f5d;
    border-radius: 14px;
    padding: 8px;
}
[data-testid="stAlert"] { border-radius: 11px; }
[data-testid="stTabs"] button { font-weight: 700; }
</style>
""", unsafe_allow_html=True)

st.sidebar.title("📟 CENTRAL DE COLETORES")
st.sidebar.caption("▣ TDC  |  Gestão de equipamentos móveis")
page = st.sidebar.radio(
    "NAVEGAÇÃO",
    [
        "Dashboard",
        "Coletores",
        "EM ESTOQUE",
        "Cadastro de Coletores",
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

SUGGESTED_MODELS = ["UROVO RT40", "MOVE FAST 2KN N", "ZEBRA MC220J", "HONEYWELL EDA60K", "HPRT"]

FUNCOES_PADRAO = [
    "SEPARACAO", "SEPARACAO CEL", "CONFERENTE REC", "CONFERENTE EXP",
    "EMPILHADOR", "CONTROLE ESTOQUE",
]
MODELOS_PADRAO = ["UROVO RT40", "MOVE FAST 2KN N", "ZEBRA MC220J", "HONEYWELL EDA60K", "HPRT"]
# Nomes completos usados na aba EM ESTOQUE para identificar cada equipamento.
MODELOS_IDENTIFICACAO = [
    "UROVO RT40",
    "MOVE FAST 2KN N",
    "ZEBRA MC220J",
    "HONEYWELL EDA60K",
]
MODELO_EXIBICAO = {
    "UROVO": "UROVO RT40",
    "UROVO RT40": "UROVO RT40",
    "MOV FEST": "MOVE FAST 2KN N",
    "MOVE FAST": "MOVE FAST 2KN N",
    "MOVE FAST 2KN N": "MOVE FAST 2KN N",
    "ZEBRA": "ZEBRA MC220J",
    "ZEBRA MC220J": "ZEBRA MC220J",
    "HONEYWELL": "HONEYWELL EDA60K",
    "HONEYWELL EDA60K": "HONEYWELL EDA60K",
}
MODELO_FABRICANTE = {
    "UROVO RT40": "UROVO",
    "MOVE FAST 2KN N": "MOVE FAST",
    "ZEBRA MC220J": "ZEBRA",
    "HONEYWELL EDA60K": "HONEYWELL",
}

def nome_modelo_identificacao(valor):
    texto = str(valor or "").strip().upper()
    return MODELO_EXIBICAO.get(texto, texto)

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


def opcoes_banco(tipo, fallback=None):
    """Busca opções no Supabase; usa os valores originais como contingência."""
    try:
        resposta = (supabase.table("listas_opcoes").select("valor")
                    .eq("tipo", tipo).eq("ativo", True).order("valor").execute())
        valores = [str(r.get("valor") or "").strip() for r in (resposta.data or [])]
        return [v for v in valores if v]
    except Exception:
        return list(fallback or [])


def salvar_opcao_banco(tipo, valor, vinculo=None, matricula=None, numero_coletor=None, fabricante=None):
    valor = str(valor or "").strip()
    if not valor:
        return
    dados = {"tipo": tipo, "valor": valor, "vinculo": vinculo,
             "matricula": matricula, "numero_coletor": numero_coletor,
             "fabricante": fabricante, "ativo": True}
    (supabase.table("listas_opcoes").upsert(dados, on_conflict="tipo,valor").execute())


def excluir_opcao_banco(tipo, valor):
    supabase.table("listas_opcoes").delete().eq("tipo", tipo).eq("valor", valor).execute()


def mapa_seriais_banco():
    # Primeiro aplica a relação de seriais já conhecida no código. Assim, os
    # equipamentos que já estavam na lista recebem o nome completo do modelo.
    mapa_modelo = {
        str(serial).strip().upper(): nome_modelo_identificacao(modelo)
        for serial, modelo in SERIAL_MODELO.items()
    }
    mapa_numero = dict(SERIAL_NUMERO_COLETOR)
    try:
        resp = (supabase.table("listas_opcoes").select("valor,vinculo,numero_coletor")
                .eq("tipo", "serial").eq("ativo", True).execute())
        for item in (resp.data or []):
            serial = str(item.get("valor") or "").strip().upper()
            if not serial:
                continue

            # O vínculo antigo (UROVO, MOV FEST, ZEBRA ou HONEYWELL) é
            # convertido para o novo nome completo. Se estiver vazio, mantém
            # o modelo identificado pela relação de seriais já existente.
            modelo_vinculado = nome_modelo_identificacao(item.get("vinculo"))
            modelo_conhecido = mapa_modelo.get(serial, "")
            if modelo_conhecido in MODELOS_IDENTIFICACAO:
                mapa_modelo[serial] = modelo_conhecido
            elif modelo_vinculado:
                mapa_modelo[serial] = modelo_vinculado

            numero_banco = str(item.get("numero_coletor") or "").strip()
            if numero_banco:
                mapa_numero[serial] = numero_banco
    except Exception:
        pass
    return mapa_modelo, mapa_numero


def mapa_fabricantes_banco():
    mapa = {}
    mapa_modelos, _ = mapa_seriais_banco()
    for serial, modelo in mapa_modelos.items():
        fabricante_modelo = MODELO_FABRICANTE.get(nome_modelo_identificacao(modelo))
        if fabricante_modelo:
            mapa[serial] = fabricante_modelo
        elif modelo:
            mapa[serial] = str(modelo).strip().upper()

    try:
        resp = (supabase.table("listas_opcoes").select("valor,fabricante,vinculo")
                .eq("tipo", "serial").eq("ativo", True).execute())
        for item in (resp.data or []):
            serial = str(item.get("valor") or "").strip().upper()
            if not serial:
                continue
            modelo = nome_modelo_identificacao(mapa_modelos.get(serial, item.get("vinculo")))
            fabricante_modelo = MODELO_FABRICANTE.get(modelo)
            fabricante_banco = str(item.get("fabricante") or "").strip().upper()
            # Padroniza também o fabricante legado, sem perder fabricante
            # próprio de modelos que não fazem parte dos quatro padronizados.
            mapa[serial] = fabricante_modelo or fabricante_banco or str(item.get("vinculo") or "").strip().upper()
    except Exception:
        pass
    return mapa


def mapa_usuarios_banco():
    mapa = dict(USUARIOS_MATRICULAS)
    try:
        resp = (supabase.table("listas_opcoes").select("valor,matricula")
                .eq("tipo", "usuario").eq("ativo", True).execute())
        for item in (resp.data or []):
            nome = str(item.get("valor") or "").strip()
            if nome:
                mapa[nome] = str(item.get("matricula") or "")
    except Exception:
        pass
    return mapa



def fetch(table):
    try:
        result = (
            supabase.table(table)
            .select("*")
            .order("created_at", desc=True)
            .execute()
        )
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
    if "modelo" in view.columns:
        view["modelo"] = view["modelo"].apply(nome_modelo_identificacao)

    if labels:
        view = view.rename(columns=labels)

    st.dataframe(view, use_container_width=True, hide_index=True)


def required_text(label, key, default=""):
    return st.text_input(label, value=str(default or ""), key=key)


def sincronizar_matricula(usuario_key, matricula_key):
    usuario_atual = st.session_state.get(usuario_key, "")
    st.session_state[matricula_key] = mapa_usuarios_banco().get(usuario_atual, "")


def atualizar_dados_pelo_serial(serial_key, modelo_key, fabricante_key, numero_key=None):
    serial_atual = str(st.session_state.get(serial_key, "")).strip().upper()
    mapa_modelo, mapa_numero = mapa_seriais_banco()
    modelo = mapa_modelo.get(serial_atual, "")
    fabricante = mapa_fabricantes_banco().get(serial_atual, modelo)
    st.session_state[modelo_key] = modelo
    st.session_state[fabricante_key] = fabricante
    if numero_key:
        st.session_state[numero_key] = mapa_numero.get(serial_atual, "")


def atualizar_modelo_pelo_serial(serial_key, modelo_key):
    serial_atual = str(st.session_state.get(serial_key, "")).strip().upper()
    mapa_modelo, _ = mapa_seriais_banco()
    st.session_state[modelo_key] = mapa_modelo.get(serial_atual, "")


def seriais_baixados():
    """Retorna seriais com baixa lógica; esses equipamentos não podem voltar à operação."""
    try:
        registros = (supabase.table("coletores").select("serial,situacao,status")
                     .execute()).data or []
    except Exception:
        registros = []
    baixados = set()
    for r in registros:
        situacao = str(r.get("situacao") or "").strip().upper()
        status = str(r.get("status") or "").strip().upper()
        if "BAIXADO" in {situacao, status}:
            serial = str(r.get("serial") or "").strip().upper()
            if serial:
                baixados.add(serial)
    return baixados


def lista_seriais_cadastrados():
    """Lista seriais ativos, excluindo os que receberam baixa lógica."""
    return sorted(set(opcoes_banco("serial", list(SERIAL_MODELO))) - seriais_baixados())


def campo_serial(label, key_prefix, coluna=None, atual="", dentro_formulario=False, modelo_key=None, fabricante_key=None, numero_key=None):
    local = coluna if coluna is not None else st
    opcoes_key = f"{key_prefix}_seriais_opcoes"
    opcoes = lista_seriais_cadastrados()
    if atual and atual.upper() not in opcoes:
        opcoes.append(atual.upper())
    opcoes = [""] + sorted(set(opcoes))
    st.session_state[opcoes_key] = opcoes
    key = f"{key_prefix}_serial"
    kwargs = {}
    if not dentro_formulario:
        if fabricante_key:
            kwargs = {"on_change": atualizar_dados_pelo_serial,
                      "args": (key, modelo_key or f"{key_prefix}_modelo_select", fabricante_key, numero_key)}
        else:
            kwargs = {"on_change": atualizar_modelo_pelo_serial,
                      "args": (key, modelo_key or f"{key_prefix}_modelo_select")}
    escolhido = local.selectbox(
        label, opcoes,
        index=opcoes.index(atual.upper()) if atual and atual.upper() in opcoes else 0,
        key=key, **kwargs
    )
    return escolhido


def campo_usuario(label, key_prefix, coluna=None, atual="", dentro_formulario=False, matricula_key=None):
    local = coluna if coluna is not None else st
    usuarios_matriculas = mapa_usuarios_banco()
    opcoes = [""] + sorted(set(usuarios_matriculas) | ({atual} if atual else set())) + ["ADICIONAR"]
    escolhido = local.selectbox(
        label, opcoes, index=opcoes.index(atual) if atual in opcoes else 0,
        key=f"{key_prefix}_usuario_sel",
        on_change=sincronizar_matricula if matricula_key and not dentro_formulario else None,
        args=(f"{key_prefix}_usuario_sel", matricula_key) if matricula_key and not dentro_formulario else None,
    )
    if escolhido == "ADICIONAR":
        novo = local.text_input("Novo usuário", key=f"{key_prefix}_usuario_novo").strip()
        nova_matricula = local.text_input("Matrícula do novo usuário", key=f"{key_prefix}_usuario_nova_matricula").strip()
        if not dentro_formulario and local.button("ADICIONAR", key=f"{key_prefix}_usuario_add"):
            if novo:
                try:
                    salvar_opcao_banco("usuario", novo, matricula=nova_matricula)
                    if matricula_key:
                        st.session_state[matricula_key] = nova_matricula
                    st.session_state[f"{key_prefix}_usuario_sel"] = novo
                    st.rerun()
                except Exception as e:
                    local.error(f"Não foi possível salvar o usuário: {e}")
        return novo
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

    situacao_opcoes = ["EM USO", "AVARIADO"]
    situacao = c2.selectbox("SITUAÇÃO", situacao_opcoes,
        index=situacao_opcoes.index(str(existing.get("situacao") or "EM USO").upper())
        if str(existing.get("situacao") or "EM USO").upper() in situacao_opcoes else 0,
        key=f"{key_prefix}_situacao")

    # Usuário e matrícula ficam sincronizados pelo cadastro fornecido.
    current_user = str(existing.get("usuario_novo") or "")
    usuario = campo_usuario("USUÁRIO / RESPONSÁVEL", key_prefix, c3, current_user, matricula_key=f"{key_prefix}_matricula")
    matricula_auto = mapa_usuarios_banco().get(usuario, str(existing.get("matricula") or ""))
    matricula = c3.text_input("MATRÍCULA", value=matricula_auto, key=f"{key_prefix}_matricula", disabled=bool(matricula_auto))
    usuario_antigo = campo_usuario(
        "USUÁRIO ANTIGO / RESPONSÁVEL (OPCIONAL)",
        f"{key_prefix}_antigo",
        c3,
        str(existing.get("usuario_antigo") or ""),
    )

    def select_add(label, options, field, col, current=""):
        tipo = {"funcao": "funcao", "galpao_setor": "galpao", "modelo": "modelo",
                "finalidade": "finalidade", "fabricante": "fabricante"}[field]
        opts_originais = opcoes_banco(tipo, options)
        mapa_opcoes_modelo = {nome_modelo_identificacao(v): v for v in opts_originais} if field == "modelo" else {v: v for v in opts_originais}
        opts = list(dict.fromkeys(mapa_opcoes_modelo.keys()))
        all_opts = opts + ([current] if current and current not in opts else []) + ["ADICIONAR", "EXCLUIR"]
        chosen = col.selectbox(label, all_opts,
            index=all_opts.index(current) if current in all_opts else 0,
            key=f"{key_prefix}_{field}_select")
        if chosen == "ADICIONAR":
            custom = col.text_input(f"Novo {label.lower()}", key=f"{key_prefix}_{field}_custom")
            if col.button("ADICIONAR", key=f"{key_prefix}_{field}_add"):
                value = custom.strip().upper()
                if value:
                    try:
                        salvar_opcao_banco(tipo, value)
                        st.rerun()
                    except Exception as e:
                        col.error(f"Não foi possível salvar a opção: {e}")
            return custom.strip().upper()
        if chosen == "EXCLUIR":
            removiveis = [v for v in opts if v != current]
            if removiveis:
                excluir = col.selectbox(f"Selecione {label.lower()} para excluir", removiveis, key=f"{key_prefix}_{field}_delete_select")
                if col.button(f"EXCLUIR {label}", key=f"{key_prefix}_{field}_delete"):
                    try:
                        excluir_opcao_banco(tipo, mapa_opcoes_modelo.get(excluir, excluir))
                        st.rerun()
                    except Exception as e:
                        col.error(f"Não foi possível excluir a opção: {e}")
            else:
                col.info("Não há opções disponíveis para excluir.")
            return current
        return nome_modelo_identificacao(chosen) if field == "modelo" else chosen

    c1, c2, c3 = st.columns(3)
    funcao = select_add("FUNÇÃO", FUNCOES_PADRAO, "funcao", c1, str(existing.get("funcao") or ""))
    setor = select_add("GALPÃO / SETOR", GALPOES_PADRAO, "galpao_setor", c2, str(existing.get("galpao_setor") or ""))
    pdv = c3.text_input("PDV", value=str(existing.get("pdv") or ""), key=f"{key_prefix}_pdv")

    c1, c2, c3 = st.columns(3)
    mapa_modelo_atual, mapa_numero_atual = mapa_seriais_banco()
    modelo_sugerido = mapa_modelo_atual.get(serial.strip().upper(), str(existing.get("modelo") or "").upper())
    modelo = select_add("MODELO", MODELOS_PADRAO, "modelo", c1, modelo_sugerido)
    if serial.strip().upper() in mapa_modelo_atual:
        modelo = mapa_modelo_atual[serial.strip().upper()]
        c1.info(f"Modelo identificado pelo serial: {modelo}")
    finalidade = select_add("FINALIDADE", FINALIDADES_PADRAO, "finalidade", c2, str(existing.get("finalidade") or ""))
    mapa_fabricantes_atual = mapa_fabricantes_banco()
    fabricante_sugerido = mapa_fabricantes_atual.get(serial.strip().upper(), str(existing.get("fabricante") or "").upper())
    fabricante = select_add("FABRICANTE", FABRICANTES_PADRAO, "fabricante", c3, fabricante_sugerido)
    if serial.strip().upper() in mapa_modelo_atual:
        fabricante = mapa_fabricantes_atual.get(serial.strip().upper(), mapa_modelo_atual[serial.strip().upper()])
        c3.info(f"Fabricante identificado pelo serial: {fabricante}")

    c1, c2, c3 = st.columns(3)
    numero_key = f"{key_prefix}_numero_coletor"
    numero_vinculado = mapa_numero_atual.get(serial.strip().upper(), "")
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
    # Mantém o botão ADICIONAR sempre visível para inclusão rápida de opções.
    b2.caption("Nas listas, use ADICIONAR para incluir opções e EXCLUIR para remover opções personalizadas.")

    if submitted:
        values = {
            "serial": serial.strip(), "situacao": situacao, "usuario_novo": usuario,
            "matricula": matricula.strip(), "usuario_antigo": usuario_antigo.strip() or None,
            "funcao": funcao, "galpao_setor": setor.strip(),
            "pdv": pdv.strip().upper(), "modelo": modelo, "fabricante": fabricante.strip(),
            "numero_coletor": mapa_numero_atual.get(serial.strip().upper(), numero.strip()), "finalidade": finalidade,
            "fornecedor": fornecedor.strip(), "data_compra": compra.isoformat(),
            "nota_fiscal": nota.strip(), "status": situacao, "detalhes": detalhes.strip(),
        }
        required = ["serial", "situacao", "usuario_novo", "matricula", "funcao", "galpao_setor", "pdv", "modelo", "finalidade"]
        missing = [COLLECTOR_LABELS.get(f, f) for f in required if not str(values.get(f, "")).strip()]
        if missing:
            st.error("Preencha os campos obrigatórios: " + ", ".join(missing))
        else:
            # O serial determina o modelo e o fabricante conforme o vínculo salvo na lista central.
            serial_chave = values["serial"].upper()
            modelo_identificado = mapa_seriais_banco()[0].get(serial_chave)
            fabricante_identificado = mapa_fabricantes_banco().get(serial_chave, "")
            if modelo_identificado:
                values["modelo"] = modelo_identificado
                values["fabricante"] = fabricante_identificado or values["fabricante"] or modelo_identificado
            try:
                if serial_chave in seriais_baixados():
                    st.error("Este serial está BAIXADO. Ele não pode ser cadastrado nem voltar ao uso.")
                    return
                registros_existentes = (
                    supabase.table("coletores")
                    .select("id, serial, numero_coletor, modelo, status, situacao")
                    .execute()
                ).data or []
                id_atual = existing.get("id")
                id_destino = id_atual
                retornando_do_estoque = False

                # Se o serial já existe no Controle de Estoque, reutiliza o mesmo registro.
                # Assim não cria duplicidade quando o equipamento reparado volta para uso.
                if is_new:
                    for registro_existente in registros_existentes:
                        serial_existente = str(registro_existente.get("serial") or "").strip().upper()
                        if serial_existente == serial_chave:
                            situacao_existente = str(registro_existente.get("situacao") or "").strip().upper()
                            status_existente = str(registro_existente.get("status") or "").strip().upper()
                            status_registro = {situacao_existente, status_existente}

                            if "EM ESTOQUE" in status_registro or "CONTROLE DE ESTOQUE" in status_registro:
                                id_destino = registro_existente.get("id")
                                retornando_do_estoque = True
                                values["situacao"] = "EM USO"
                                values["status"] = "EM USO"
                                break
                            elif "BAIXADO" in status_registro:
                                # Mantém o registro antigo no histórico e permite
                                # cadastrar uma nova ocorrência do mesmo equipamento.
                                continue
                            else:
                                st.error("Esse serial já está cadastrado em outro coletor.")
                                return

                for registro_existente in registros_existentes:
                    if id_destino is not None and str(registro_existente.get("id")) == str(id_destino):
                        continue

                    situacao_existente = str(registro_existente.get("situacao") or "").strip().upper()
                    status_existente = str(registro_existente.get("status") or "").strip().upper()
                    status_registro = {situacao_existente, status_existente}

                    # Registros baixados permanecem no banco, mas não bloqueiam
                    # o reaproveitamento do serial nem do número do coletor.
                    if "BAIXADO" in status_registro:
                        continue

                    serial_existente = str(registro_existente.get("serial") or "").strip().upper()
                    numero_existente = str(registro_existente.get("numero_coletor") or "").strip()
                    if serial_existente and serial_existente == serial_chave:
                        st.error("Esse serial já está cadastrado em outro coletor.")
                        return
                    modelo_existente = nome_modelo_identificacao(registro_existente.get("modelo"))
                    modelo_atual = nome_modelo_identificacao(values.get("modelo"))
                    if (
                        values["numero_coletor"]
                        and numero_existente == values["numero_coletor"]
                        and modelo_existente
                        and modelo_atual
                        and modelo_existente == modelo_atual
                    ):
                        st.error("Esse número de coletor já está vinculado a outro equipamento do mesmo modelo.")
                        return

                save_record("coletores", values, id_destino)
                if retornando_do_estoque:
                    # Finaliza o ciclo da avaria para que o coletor volte a contar como EM USO.
                    ocorrencias = (supabase.table("avariados").select("id, status")
                                   .eq("serial", serial_chave).execute()).data or []
                    for ocorrencia in ocorrencias:
                        if str(ocorrencia.get("status") or "").strip().upper() == "REPARADO":
                            save_record("avariados", {"status": "REINTEGRADO"}, ocorrencia["id"])
                    st.success("Coletor retirado do estoque e cadastrado novamente como EM USO.")
                else:
                    st.success("Coletor salvo com sucesso.")
                st.rerun()
            except Exception as e:
                st.error(f"Não foi possível salvar. Confira se as novas colunas PDV e MATRÍCULA já foram criadas no Supabase. Detalhe: {e}")


def pagina_cadastro_coletor_serial():
    st.title("Cadastro de Novos Coletores")
    st.caption("Cadastre ou exclua seriais na lista central. Os seriais cadastrados ficam disponíveis automaticamente no campo SERIAL da aba Coletores.")

    st.subheader("Cadastrar novo coletor na lista")
    serial_novo = st.text_input("SERIAL", key="novo_serial_lista").strip().upper()
    modelos_originais = opcoes_banco("modelo", MODELOS_PADRAO)
    modelos = list(dict.fromkeys(nome_modelo_identificacao(v) for v in modelos_originais))
    fabricantes = opcoes_banco("fabricante", FABRICANTES_PADRAO)
    c1, c2 = st.columns(2)
    modelo_escolhido = c1.selectbox(
        "MODELO", [""] + modelos + ["OUTROS"], key="novo_serial_modelo"
    )
    if modelo_escolhido == "OUTROS":
        modelo_novo = c1.text_input("DIGITE O MODELO", key="novo_serial_modelo_outro").strip().upper()
    else:
        modelo_novo = modelo_escolhido
    fabricante_novo = c2.selectbox("FABRICANTE", [""] + fabricantes, key="novo_serial_fabricante")
    numero_novo = st.text_input("NÚMERO DO COLETOR", key="novo_serial_numero").strip()

    if st.button("CADASTRAR NOVO COLETOR", type="primary", use_container_width=True, key="btn_cadastrar_novo_serial"):
        if not serial_novo or not modelo_novo or not fabricante_novo or not numero_novo:
            st.error("Preencha SERIAL, MODELO, FABRICANTE e NÚMERO DO COLETOR.")
        else:
            try:
                existentes = (supabase.table("listas_opcoes").select("valor,vinculo,numero_coletor")
                              .eq("tipo", "serial").eq("ativo", True).execute()).data or []
                if any(str(r.get("valor") or "").strip().upper() == serial_novo for r in existentes):
                    st.error("Esse SERIAL já existe na lista de opções.")
                elif any(str(r.get("numero_coletor") or "").strip() == numero_novo
                         and str(r.get("vinculo") or "").strip().upper() == modelo_novo.upper()
                         for r in existentes):
                    st.error("Esse número já está vinculado a outro serial desse modelo.")
                else:
                    # Também registra modelos/fabricantes novos nas listas para reutilização futura.
                    if modelo_novo not in modelos:
                        salvar_opcao_banco("modelo", modelo_novo)
                    if fabricante_novo not in fabricantes:
                        salvar_opcao_banco("fabricante", fabricante_novo)
                    salvar_opcao_banco("serial", serial_novo, modelo_novo,
                                       numero_coletor=numero_novo,
                                       fabricante=fabricante_novo)
                    st.success("Novo coletor cadastrado. O serial já estará disponível na aba Coletores.")
                    st.rerun()
            except Exception as e:
                st.error(f"Não foi possível cadastrar o serial: {e}")

    st.divider()
    st.subheader("Excluir serial da lista")
    seriais = lista_seriais_cadastrados()
    if seriais:
        chave_exclusao = f"serial_opcao_excluir_{len(seriais)}_{seriais[0]}_{seriais[-1]}"
        serial_excluir = st.selectbox("Selecione o SERIAL que deseja excluir", [""] + seriais,
                                     key=chave_exclusao)
        if st.button("EXCLUIR SERIAL", key="btn_excluir_serial_opcao", type="secondary"):
            if not serial_excluir:
                st.warning("Selecione um serial para excluir.")
            else:
                try:
                    excluir_opcao_banco("serial", serial_excluir)
                    st.success("Serial excluído da lista de opções. Ele não aparecerá mais na lista de seriais da aba Coletores.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Não foi possível excluir o serial: {e}")
    else:
        st.info("Não há seriais cadastrados na lista de opções.")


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
                status.isin(["EM MANUTENÇÃO", "SUCATA"]),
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
            modelo_sugerido_avaria = nome_modelo_identificacao(SERIAL_MODELO.get(str(serial).strip().upper(), ""))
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
                    modelo_final = nome_modelo_identificacao(SERIAL_MODELO.get(serial.strip().upper(), modelo.strip().upper()))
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
                        .order("created_at", desc=True)
                        .execute()
                    )
                    if not cadastro.data:
                        st.error("Esse SERIAL não foi encontrado na aba Coletores. Confira o número antes de registrar a avaria.")
                    else:
                        coletor_original = cadastro.data[0]
                        campos_status = {}
                        status_coletor_avaria = "SUCATA" if sucata == "SIM" else "AVARIADO"
                        if "status" in coletor_original:
                            campos_status["status"] = status_coletor_avaria
                        if "situacao" in coletor_original:
                            campos_status["situacao"] = status_coletor_avaria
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
                serial_status = str(registro.get("serial") or "").strip()
                status_payload = {"status": novo_status, "sucata": "SIM" if novo_status == "SUCATA" else "NÃO"}
                save_record("avariados", status_payload, registro["id"])

                # Mantém o status patrimonial sincronizado com a ocorrência de avaria.
                encontrados = (supabase.table("coletores").select("id, status, situacao, created_at")
                               .eq("serial", serial_status).order("created_at", desc=True).execute()).data or []
                if encontrados:
                    coletor = encontrados[0]
                    if novo_status == "REPARADO":
                        status_coletor = "EM ESTOQUE"
                        mensagem = "Coletor reparado e enviado automaticamente para EM ESTOQUE."
                    elif novo_status == "SUCATA":
                        status_coletor = "SUCATA"
                        mensagem = "Coletor retirado dos avariados e contabilizado como SUCATA."
                    else:
                        status_coletor = "AVARIADO"
                        mensagem = "Coletor permanece na lista de avariados."
                    alteracoes = {}
                    if "status" in coletor:
                        alteracoes["status"] = status_coletor
                    if "situacao" in coletor:
                        alteracoes["situacao"] = status_coletor
                    if alteracoes:
                        supabase.table("coletores").update(alteracoes).eq("id", coletor["id"]).execute()
                else:
                    mensagem = "Status da ocorrência atualizado; não localizei o cadastro patrimonial pelo serial."
                st.success(mensagem)
                st.rerun()
            except Exception as e:
                st.error(f"Erro ao atualizar status: {e}")


def calcular_estoque_disponivel():
    """Estoque = seriais ativos da lista central sem vínculo operacional ou baixa."""
    seriais = set(lista_seriais_cadastrados())
    registros = fetch("coletores")
    ultimo_status = {}
    if not registros.empty and "serial" in registros.columns:
        for _, row in registros.iterrows():
            serial = str(row.get("serial") or "").strip().upper()
            if not serial or serial not in seriais or serial in ultimo_status:
                continue
            situacao = str(row.get("situacao") or "").strip().upper()
            status = str(row.get("status") or "").strip().upper()
            estados = {situacao, status}
            if "BAIXADO" in estados:
                ultimo_status[serial] = "BAIXADO"
            elif "EM USO" in estados:
                ultimo_status[serial] = "EM USO"
            elif "AVARIADO" in estados:
                ultimo_status[serial] = "AVARIADO"
            elif "SUCATA" in estados:
                ultimo_status[serial] = "SUCATA"
            elif "EM ESTOQUE" in estados or "CONTROLE DE ESTOQUE" in estados:
                ultimo_status[serial] = "EM ESTOQUE"
            else:
                ultimo_status[serial] = "EM ESTOQUE"
    return sorted(serial for serial in seriais
                  if ultimo_status.get(serial, "EM ESTOQUE") == "EM ESTOQUE")


def pagina_em_estoque():
    st.title("EM ESTOQUE")
    st.caption("Coletores disponíveis e ainda não vinculados a nenhum usuário. Seriais novos da lista central entram automaticamente aqui.")

    estoque = calcular_estoque_disponivel()
    registros = fetch("coletores")
    baixados = seriais_baixados()
    mapa_modelos, mapa_numeros = mapa_seriais_banco()
    mapa_fabricantes = mapa_fabricantes_banco()

    st.metric("COLETORES DISPONÍVEIS", len(estoque))
    if estoque:
        dados = [{"SERIAL": serial, "MODELO": nome_modelo_identificacao(mapa_modelos.get(serial, "")),
                  "FABRICANTE": mapa_fabricantes.get(serial, ""),
                  "NÚMERO DO COLETOR": mapa_numeros.get(serial, ""),
                  "SITUAÇÃO": "EM ESTOQUE"} for serial in estoque]
        show_table(pd.DataFrame(dados))
    else:
        st.info("Não há coletores disponíveis em estoque.")

    st.divider()
    st.subheader("Adicionar novo coletor ao estoque")
    with st.expander("➕ ADICIONAR", expanded=False):
        serial_novo = st.text_input("SERIAL", key="estoque_novo_serial").strip().upper()
        c1, c2 = st.columns(2)
        modelo_novo = c1.selectbox("MODELO", [""] + MODELOS_IDENTIFICACAO, key="estoque_novo_modelo")
        fabricante_novo = MODELO_FABRICANTE.get(modelo_novo, "")
        if modelo_novo:
            c1.caption(f"Fabricante identificado: {fabricante_novo}")
        numero_novo = c2.text_input("NÚMERO DO COLETOR", key="estoque_novo_numero").strip()
        if st.button("ADICIONAR AO ESTOQUE", type="primary", key="btn_estoque_adicionar"):
            if not all([serial_novo, modelo_novo, numero_novo]):
                st.error("Preencha todos os campos.")
            elif serial_novo in baixados:
                st.error("Este serial está BAIXADO e não pode ser reutilizado.")
            elif serial_novo in set(lista_seriais_cadastrados()):
                st.error("Este serial já está cadastrado e aparece automaticamente no estoque ou em outra situação.")
            else:
                try:
                    salvar_opcao_banco("serial", serial_novo, modelo_novo,
                                       numero_coletor=numero_novo, fabricante=fabricante_novo)
                    st.success("Coletor adicionado à lista central e incluído automaticamente no estoque.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Não foi possível adicionar: {e}")

    st.divider()
    st.subheader("Baixar coletor")
    if estoque:
        serial_baixar = st.selectbox("Selecione o serial para BAIXAR", [""] + estoque, key="estoque_serial_baixar")
        observacao_baixa = st.text_area(
            "OBSERVAÇÃO DA BAIXA (informe o motivo)",
            placeholder="Ex.: equipamento danificado, extraviado, devolvido ou substituído.",
            key="estoque_observacao_baixa",
        ).strip()
        if st.button("EXCLUIR / MARCAR COMO BAIXADO", type="secondary", key="btn_estoque_baixar"):
            if not serial_baixar:
                st.warning("Selecione um serial.")
            elif not observacao_baixa:
                st.warning("Informe a observação e o motivo da baixa.")
            else:
                try:
                    existentes = (supabase.table("coletores").select("id,serial,detalhes")
                                  .eq("serial", serial_baixar).execute()).data or []
                    if existentes:
                        detalhes_atuais = str(existentes[0].get("detalhes") or "").strip()
                        registro_observacao = f"OBSERVAÇÃO DA BAIXA: {observacao_baixa}"
                        detalhes_atualizados = (detalhes_atuais + "\n" + registro_observacao).strip() if detalhes_atuais else registro_observacao
                        supabase.table("coletores").update({
                            "situacao": "BAIXADO",
                            "status": "BAIXADO",
                            "detalhes": detalhes_atualizados,
                        }).eq("id", existentes[0]["id"]).execute()
                    else:
                        payload = {
                            "serial": serial_baixar,
                            "situacao": "BAIXADO",
                            "status": "BAIXADO",
                            # Este registro representa somente a baixa do serial no estoque;
                            # os campos obrigatórios recebem identificação explícita da operação,
                            # sem atribuir o equipamento a um funcionário ou PDV real.
                            # Preenche os campos obrigatórios da tabela para que a baixa
                            # de um serial ainda não cadastrado em coletores não falhe.
                            "usuario_novo": "BAIXA DE ESTOQUE",
                            "matricula": "N/A - BAIXA DE ESTOQUE",
                            "usuario_antigo": "N/A - BAIXA DE ESTOQUE",
                            "funcao": "BAIXA DE ESTOQUE",
                            "galpao_setor": "BAIXA DE ESTOQUE",
                            "pdv": "N/A - BAIXA DE ESTOQUE",
                            "modelo": mapa_modelos.get(serial_baixar, "NÃO IDENTIFICADO") or "NÃO IDENTIFICADO",
                            "fabricante": mapa_fabricantes.get(serial_baixar, "NÃO IDENTIFICADO") or "NÃO IDENTIFICADO",
                            "numero_coletor": mapa_numeros.get(serial_baixar, "") or "NÃO INFORMADO",
                            "finalidade": "BAIXA DE ESTOQUE",
                            "fornecedor": "NÃO INFORMADO - BAIXA DE ESTOQUE",
                            # A coluna data_compra é mantida preenchida para respeitar
                            # o NOT NULL legado; a observação esclarece que a compra é desconhecida.
                            "data_compra": date.today().isoformat(),
                            "nota_fiscal": "NÃO INFORMADA - BAIXA DE ESTOQUE",
                            "detalhes": (
                                "DATA DE COMPRA NÃO INFORMADA. REGISTRO CRIADO PARA BAIXA DE ESTOQUE.\n"
                                f"OBSERVAÇÃO DA BAIXA: {observacao_baixa}"
                            ),
                        }
                        supabase.table("coletores").insert(payload).execute()
                    st.success("Serial marcado como BAIXADO. O motivo ficou registrado no histórico do coletor.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Não foi possível baixar o coletor: {e}")
    else:
        st.caption("Não há seriais em estoque para baixar.")


if page == "Dashboard":
    st.title("Dashboard • Controle de Coletores")

    coletores = fetch("coletores")
    pdvs = fetch("quantidade_pdv")
    modelos = fetch("quantidade_modelo")
    avariados = fetch("avariados")

    em_uso_df = filter_em_uso(coletores, avariados)
    total_em_uso = len(em_uso_df)
    if not avariados.empty and "status" in avariados.columns:
        status_avarias = avariados["status"].fillna("EM MANUTENÇÃO").astype(str).str.upper().str.strip()
        total_avariados = int(status_avarias.eq("EM MANUTENÇÃO").sum())
    else:
        total_avariados = len(avariados)

    if not coletores.empty:
        status_patrimonio = coletores.get("situacao", pd.Series("", index=coletores.index)).fillna("").astype(str).str.upper().str.strip()
        status_patrimonio_alt = coletores.get("status", pd.Series("", index=coletores.index)).fillna("").astype(str).str.upper().str.strip()
        total_controle_estoque = len(calcular_estoque_disponivel())
        total_sucata = int((status_patrimonio.eq("SUCATA") | status_patrimonio_alt.eq("SUCATA")).sum())
    else:
        total_controle_estoque = len(calcular_estoque_disponivel())
        total_sucata = 0

    # Inclui ocorrências de sucata sem cadastro patrimonial correspondente, sem duplicar seriais.
    if not avariados.empty and "status" in avariados.columns:
        sucata_avarias = avariados[avariados["status"].fillna("").astype(str).str.upper().str.strip().eq("SUCATA")]
        seriais_sucata_patrimonio = set(coletores.loc[
            coletores.get("situacao", pd.Series("", index=coletores.index)).fillna("").astype(str).str.upper().str.strip().eq("SUCATA") |
            coletores.get("status", pd.Series("", index=coletores.index)).fillna("").astype(str).str.upper().str.strip().eq("SUCATA"),
            "serial"
        ].fillna("").astype(str).str.strip()) if not coletores.empty and "serial" in coletores.columns else set()
        extras_sucata = sucata_avarias[~sucata_avarias["serial"].fillna("").astype(str).str.strip().isin(seriais_sucata_patrimonio)] if "serial" in sucata_avarias.columns else sucata_avarias
        total_sucata += len(extras_sucata)

    total_modelos = 0
    if not modelos.empty and "quantidade" in modelos.columns:
        total_modelos = int(
            pd.to_numeric(
                modelos["quantidade"], errors="coerce"
            ).fillna(0).sum()
        )

    # Indicadores patrimoniais e operacionais.
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("COLETORES EM USO", total_em_uso)
    m2.metric("COLETORES AVARIADOS", total_avariados)
    m3.metric("EM ESTOQUE", total_controle_estoque)
    m4.metric("SUCATA", total_sucata)
    m5.metric("QUANTIDADE TOTAL POR MODELO", total_modelos)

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


elif page == "Coletores":
    st.title("Coletores")
    st.caption(
        "Cadastro patrimonial dos equipamentos. "
        "Cadastro com seleção de função, modelo, finalidade e responsável."
    )

    with st.expander("➕ Cadastrar novo coletor", expanded=True):
        collector_form()

    df = fetch("coletores")
    st.subheader("Coletores cadastrados")

    if not df.empty:
        # Exclusão lógica: os registros BAIXADOS permanecem no Supabase,
        # mas ficam ocultos da lista operacional por padrão.
        status_situacao = df.get("situacao", pd.Series("", index=df.index)).fillna("").astype(str).str.upper().str.strip()
        status_alternativo = df.get("status", pd.Series("", index=df.index)).fillna("").astype(str).str.upper().str.strip()
        baixados_mask = status_situacao.eq("BAIXADO") | status_alternativo.eq("BAIXADO")
        mostrar_baixados = st.checkbox(
            "Mostrar também registros baixados (mantidos no banco)",
            value=False,
            key="mostrar_coletores_baixados",
        )
        df_visivel = df if mostrar_baixados else df[~baixados_mask].copy()

        q = st.text_input(
            "Pesquisar por serial, usuário, modelo, setor ou status"
        )
        filtered = df_visivel

        if q:
            mask = filtered.astype(str).apply(
                lambda col: col.str.contains(
                    q,
                    case=False,
                    na=False,
                )
            ).any(axis=1)
            filtered = filtered[mask]

        show_table(filtered, COLLECTOR_LABELS)
        st.markdown("**Editar ou excluir coletor**")

        # Não oferece edição/exclusão operacional para baixados, a menos que
        # o usuário habilite a visualização histórica acima.
        df_gerenciar = df_visivel
        choices = {
            f"{row.get('serial')} — {row.get('modelo')} ({row.get('id')})": row
            for _, row in df_gerenciar.iterrows()
        }

        if choices:
            chosen = st.selectbox(
                "Selecione o coletor",
                list(choices.keys()),
            )
            selected = choices[chosen]

            with st.expander("Editar coletor selecionado"):
                collector_form(
                    selected,
                    key_prefix=f"edit_{selected['id']}",
                )

            situacao_selecionada = str(selected.get("situacao") or selected.get("status") or "").strip().upper()
            status_selecionado = str(selected.get("status") or selected.get("situacao") or "").strip().upper()
            if "BAIXADO" not in {situacao_selecionada, status_selecionado} and (
                "EM USO" in {situacao_selecionada, status_selecionado}
            ):
                st.markdown("**Devolver equipamento ao estoque**")
                confirmar_devolucao = st.checkbox(
                    "Confirmo que este coletor está sendo retirado do funcionário e ficará disponível para novo cadastro.",
                    key=f"confirmar_devolucao_estoque_{selected['id']}",
                )
                if st.button(
                    "DAR BAIXA DO FUNCIONÁRIO E DEVOLVER AO ESTOQUE",
                    type="secondary",
                    disabled=not confirmar_devolucao,
                    key=f"devolver_estoque_{selected['id']}",
                ):
                    try:
                        usuario_anterior = str(selected.get("usuario_novo") or "").strip()
                        alteracoes = {
                            "situacao": "EM ESTOQUE",
                            "status": "EM ESTOQUE",
                            "usuario_antigo": usuario_anterior or selected.get("usuario_antigo"),
                            # Limpa o vínculo sem gravar NULL em colunas que podem
                            # possuir restrição NOT NULL no Supabase.
                            "usuario_novo": "",
                            "matricula": "",
                            "funcao": "",
                            "galpao_setor": "",
                            "pdv": "",
                        }
                        supabase.table("coletores").update(alteracoes).eq("id", selected["id"]).execute()
                        st.success("Vínculo encerrado. O coletor voltou para EM ESTOQUE e poderá receber um novo cadastro na aba Coletores.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Não foi possível devolver o coletor ao estoque: {e}")

        else:
            st.info("Não há coletores ativos nesta lista. Os registros baixados continuam guardados no banco de dados.")
    else:
        st.info("Nenhum coletor cadastrado.")


elif page == "EM ESTOQUE":
    pagina_em_estoque()


elif page == "Cadastro de Coletores":
    pagina_cadastro_coletor_serial()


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
st.sidebar.caption("▣ CONTROLE OPERACIONAL  •  TDC")
