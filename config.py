# ================================================================
#  FILE: rca_dashboard.py
#  Solar Cell IV — RCA Dashboard  (matches dashboard.html UI exactly)
#
#  Layout:
#    • Sticky header: logo + title + filters + status dot
#    • 8 KPI cards with coloured gauge bars (IBM Plex Mono)
#    • Mid row: Left feed list | Right RCA cause panel
#    • Sparkline trend row (SVG-style mini charts)
#    • Bottom stats bar
#
#  ✅  Direct MySQL connection — NO server.py needed
#  DATABASE: mes_doris @ 10.1.53.15:9030  TABLE: waf_iv_result
#
#  INSTALL:  pip install streamlit pandas mysql-connector-python plotly
#  RUN:      streamlit run rca_dashboard.py
# ================================================================

import time
from datetime import datetime

import mysql.connector
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ── page config ──────────────────────────────────────────────────
st.set_page_config(
    page_title="Solar IV — RCA",
    page_icon="☀️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ================================================================
#  CSS — exactly matches dashboard.html variables & classes
# ================================================================
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@300;400;500;600;700&display=swap');

:root{
  --bg:#04090f;--surface:#080f1a;--panel:#0c1625;
  --border:rgba(30,100,200,.13);--border-hi:rgba(30,100,200,.3);
  --text:#b8cfe8;--muted:#2e4a6a;--white:#e8f2ff;
  --voc:#ff6b6b;--isc:#4dabf7;--ff:#40c057;--rs:#fcc419;
  --rsh:#cc5de8;--eta:#f783ac;--pmpp:#20c997;--jsc:#74c0fc;
  --ok:#40c057;--warn:#fcc419;--bad:#ff6b6b;
}
html,body,[data-testid="stApp"],[data-testid="stAppViewContainer"],
[data-testid="stMain"],[data-testid="block-container"]{
  background:var(--bg)!important;color:var(--text);
  font-family:'IBM Plex Sans',sans-serif;
}
[data-testid="block-container"]{padding:0 8px 0 8px!important;max-width:100%!important}
#MainMenu,footer,header,[data-testid="stToolbar"]{visibility:hidden!important;height:0!important}
section[data-testid="stSidebar"]{background:var(--surface)!important}
::-webkit-scrollbar{width:3px;height:3px}
::-webkit-scrollbar-thumb{background:rgba(30,100,200,.2);border-radius:2px}

/* ── panel ── */
.panel{background:var(--panel);border:1px solid var(--border);border-radius:8px}
.panel:hover{border-color:var(--border-hi);transition:border-color .2s}

/* ── header row ── */
.dash-hdr{background:var(--surface);border-bottom:1px solid var(--border);
  padding:8px 14px;display:flex;align-items:center;gap:12px;margin-bottom:8px}
.dash-logo{width:28px;height:28px;border-radius:6px;flex-shrink:0;
  background:linear-gradient(135deg,#1864ab,#862e9c);
  display:grid;place-items:center;font-size:13px;color:#fff;font-weight:700}
.dash-title{font-size:14px;font-weight:700;color:var(--white);letter-spacing:.01em}
.dash-sub{font-size:10px;color:var(--muted);font-family:'IBM Plex Mono',monospace}

/* ── status dot ── */
@keyframes ping{75%,100%{transform:scale(2.2);opacity:0}}
.dot-live{width:7px;height:7px;border-radius:50%;background:#40c057;
  display:inline-block;position:relative;vertical-align:middle;margin-right:4px}
.dot-live::before{content:'';position:absolute;inset:0;border-radius:50%;
  background:#40c057;animation:ping 1.4s ease infinite}
.dot-dead{width:7px;height:7px;border-radius:50%;background:#495057;
  display:inline-block;vertical-align:middle;margin-right:4px}
.status-lbl{font-size:11px;font-weight:600;font-family:'IBM Plex Mono',monospace}

/* ── KPI card ── */
.kpi-card{background:var(--panel);border:1px solid var(--border);border-radius:8px;
  padding:10px 12px;height:100%}
.kpi-card:hover{border-color:var(--border-hi)}
.kpi-label{font-size:10px;font-weight:600;font-family:'IBM Plex Mono',monospace;margin-bottom:3px}
.kpi-val{font-family:'IBM Plex Mono',monospace;font-size:19px;font-weight:600;
  color:var(--white);line-height:1.1}
.kpi-val.bad{color:var(--bad)!important}
.kpi-sub{font-size:9px;color:var(--muted);margin:3px 0 6px}
.bar-track{height:4px;background:rgba(255,255,255,.05);border-radius:2px;overflow:hidden}
.bar-fill{height:100%;border-radius:2px}
.bar-range{display:flex;justify-content:space-between;margin-top:2px;
  font-family:'IBM Plex Mono',monospace;font-size:9px;color:var(--muted)}

/* ── param colour helpers ── */
.cv{color:var(--voc)}.ci{color:var(--isc)}.cf{color:var(--ff)}.cr{color:var(--rs)}
.csh{color:var(--rsh)}.ce{color:var(--eta)}.cp{color:var(--pmpp)}.cj{color:var(--jsc)}

/* ── feed panel ── */
.feed-hdr2{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.feed-title{font-size:11px;font-weight:600;color:var(--white);
  letter-spacing:.06em;text-transform:uppercase}
.feed-count{font-family:'IBM Plex Mono',monospace;font-size:10px;padding:2px 7px;
  border-radius:12px;background:rgba(24,100,171,.1);color:#74c0fc;
  border:1px solid rgba(24,100,171,.2)}

/* ── feed rows ── */
.frow{display:flex;align-items:center;justify-content:space-between;
  padding:7px 9px;border-radius:6px;border:1px solid var(--border);
  margin-bottom:3px;cursor:pointer;background:transparent}
.frow:hover{background:rgba(255,255,255,.02);border-color:var(--border-hi)}
.frow.sel{border-color:rgba(24,100,171,.5)!important;background:rgba(24,100,171,.07)!important}
.frow.hi{border-left:2px solid var(--bad)!important}
.frow.md{border-left:2px solid var(--warn)!important}
.frow-l{display:flex;align-items:center;gap:7px}
.frow-r{display:flex;align-items:center;gap:3px;flex-wrap:wrap;justify-content:flex-end}
.fdot{width:6px;height:6px;border-radius:50%;flex-shrink:0}
.fcell{font-family:'IBM Plex Mono',monospace;font-size:11px;font-weight:600;color:var(--white)}
.fsub{font-size:10px;color:var(--muted)}
.ts{font-family:'IBM Plex Mono',monospace;font-size:9px;color:var(--muted)}
.apill{font-family:'IBM Plex Mono',monospace;font-size:9px;font-weight:600;
  padding:1px 4px;border-radius:3px;border:1px solid currentColor}

/* ── RCA panel ── */
.rca-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.rca-title{font-size:11px;font-weight:600;color:var(--white);
  letter-spacing:.06em;text-transform:uppercase}
.rca-meta{font-size:10px;color:var(--muted);font-family:'IBM Plex Mono',monospace}
.alarm-badge{font-size:10px;padding:2px 7px;border-radius:12px;
  background:rgba(255,107,107,.08);color:#ff8787;border:1px solid rgba(255,107,107,.2);
  font-family:'IBM Plex Mono',monospace}
.alarm-bar{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:9px;min-height:22px}
.alarm-pill{font-family:'IBM Plex Mono',monospace;font-size:11px;padding:3px 9px;
  border-radius:12px;border:1px solid currentColor;display:inline-block}
.ok-pill{font-size:11px;padding:3px 9px;border-radius:12px;
  background:rgba(64,192,87,.08);color:#69db7c;border:1px solid rgba(64,192,87,.2)}

/* ── cause cards ── */
.cause-card{border-radius:6px;padding:8px 10px;border:1px solid transparent;margin-bottom:4px}
.cause-card.sev-high  {border-left:3px solid var(--bad);  background:rgba(255,107,107,.05);border-color:rgba(255,107,107,.12)}
.cause-card.sev-medium{border-left:3px solid var(--warn); background:rgba(252,196,25,.05); border-color:rgba(252,196,25,.12)}
.cause-card.sev-low   {border-left:3px solid var(--ok);   background:rgba(64,192,87,.05);  border-color:rgba(64,192,87,.12)}
.ctop{display:flex;align-items:center;justify-content:space-between;margin-bottom:4px}
.cleft{display:flex;align-items:center;gap:6px}
.ptag{font-family:'IBM Plex Mono',monospace;font-size:10px;font-weight:600;
  padding:1px 5px;border-radius:3px;border:1px solid currentColor}
.sev-badge{font-size:9px;font-family:'IBM Plex Mono',monospace;font-weight:700;
  padding:1px 5px;border-radius:3px;border:1px solid transparent}
.sev-badge.high  {color:var(--bad); background:rgba(255,107,107,.1);border-color:rgba(255,107,107,.25)}
.sev-badge.medium{color:var(--warn);background:rgba(252,196,25,.1); border-color:rgba(252,196,25,.25)}
.sev-badge.low   {color:var(--ok);  background:rgba(64,192,87,.1);  border-color:rgba(64,192,87,.25)}
.cause-title{font-size:12px;font-weight:600;color:var(--white);margin-bottom:1px}
.cause-effect{font-size:11px;color:var(--muted)}
.cause-action{font-size:11px;color:#60a5fa;margin-top:2px}

/* ── trend row ── */
.spark-wrap{background:var(--panel);border:1px solid var(--border);border-radius:8px;
  padding:12px;margin-top:8px}
.spark-hdr{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
.spark-section-title{font-size:11px;font-weight:600;color:var(--white);
  letter-spacing:.06em;text-transform:uppercase}
.spark-ts{font-size:10px;color:var(--muted)}
.spark-label{font-family:'IBM Plex Mono',monospace;font-size:11px;font-weight:600}
.spark-val{font-family:'IBM Plex Mono',monospace;font-size:11px;font-weight:600;color:var(--white)}
.spark-val.alarm{color:var(--bad)!important}
.spark-unit{font-family:'IBM Plex Mono',monospace;font-size:9px;color:var(--muted);margin-top:1px}

/* ── stats bar ── */
.stats-bar{background:var(--panel);border:1px solid var(--border);border-radius:8px;
  padding:10px 15px;display:flex;gap:18px;flex-wrap:wrap;align-items:center;margin-top:8px}
.stat{display:flex;flex-direction:column;gap:1px}
.stat-lbl{font-size:9px;color:var(--muted);text-transform:uppercase;letter-spacing:.07em}
.stat-val{font-family:'IBM Plex Mono',monospace;font-size:13px;font-weight:600;color:var(--white)}
.stat-val.ok  {color:var(--ok)}
.stat-val.warn{color:var(--warn)}
.stat-val.bad {color:var(--bad)}
.sdiv{width:1px;height:24px;background:var(--border);align-self:center}

/* streamlit widget overrides */
div[data-testid="stSelectbox"]>div>div{
  background:rgba(255,255,255,.04)!important;border:1px solid var(--border)!important;
  color:var(--white)!important;font-family:'IBM Plex Mono',monospace!important;font-size:11px!important;
  min-height:28px!important}
div[data-testid="stNumberInput"]>div>div>input{
  background:rgba(255,255,255,.04)!important;border:1px solid var(--border)!important;
  color:var(--white)!important;font-family:'IBM Plex Mono',monospace!important;font-size:11px!important}
div[data-testid="stButton"]>button{
  background:rgba(24,100,171,.18)!important;color:#74c0fc!important;
  border:1px solid rgba(24,100,171,.35)!important;
  font-size:11px!important;font-weight:600!important;padding:3px 10px!important}
div[data-testid="stCheckbox"]>label{color:var(--text)!important;font-size:12px!important}
</style>
""", unsafe_allow_html=True)

# ================================================================
#  CONFIG
# ================================================================
DB = {
    "host":               "10.1.53.15",
    "port":               9030,
    "user":               "dbreader",
    "password":           "dbreader",
    "database":           "mes_doris",
    "connection_timeout": 5,
}
TABLE = "waf_iv_result"

PARAMS_META = {
    "Voc":  {"low":0.650,"high":0.720, "unit":"V",      "col":"#ff6b6b","css":"cv", "lbl":"Voc",  "dp":4},
    "Isc":  {"low":12.0, "high":15.0,  "unit":"A",      "col":"#4dabf7","css":"ci", "lbl":"Isc",  "dp":3},
    "FF":   {"low":78.0, "high":85.0,  "unit":"%",      "col":"#40c057","css":"cf", "lbl":"FF",   "dp":2},
    "Rs":   {"low":0.0,  "high":0.05,  "unit":"Ω",      "col":"#fcc419","css":"cr", "lbl":"Rs",   "dp":4},
    "Rsh":  {"low":400.0,"high":9999.0,"unit":"Ω",      "col":"#cc5de8","css":"csh","lbl":"Rsh",  "dp":0},
    "Eta":  {"low":21.0, "high":24.5,  "unit":"%",      "col":"#f783ac","css":"ce", "lbl":"Eta",  "dp":3},
    "Pmpp": {"low":6.0,  "high":9.0,   "unit":"W",      "col":"#20c997","css":"cp", "lbl":"Pmpp", "dp":3},
    "Jsc":  {"low":38.0, "high":43.0,  "unit":"mA/cm²", "col":"#74c0fc","css":"cj", "lbl":"Jsc",  "dp":2},
}
PARAMS = list(PARAMS_META.keys())

CAUSES = [
    {"param":"Voc","stage":"Diffusion",      "cause":"Sheet resistance out of spec",        "effect":"High emitter recombination → low Voc",               "action":"Check furnace profile, measure sheet resistance",       "sev":"high"},
    {"param":"Voc","stage":"Passivation",    "cause":"Al2O3/SiO2 thickness deviation",      "effect":"Poor rear surface passivation",                      "action":"Verify ALD/PECVD recipe, measure ellipsometry",         "sev":"high"},
    {"param":"Voc","stage":"PECVD",          "cause":"Hydrogen content < 8% in SiNx",       "effect":"Poor bulk passivation, increased defect density",    "action":"Check SiH4/NH3 gas ratio, verify PECVD power",          "sev":"high"},
    {"param":"Voc","stage":"Metallization",  "cause":"Peak firing temp > 850°C",            "effect":"Junction damage from excessive thermal budget",       "action":"Reduce belt furnace peak temp, check profile",          "sev":"high"},
    {"param":"Voc","stage":"Wet Chemical",   "cause":"Incomplete cleaning / contamination", "effect":"Metal contamination increases recombination",         "action":"Check DI water quality, bath refresh cycle",            "sev":"medium"},
    {"param":"Isc","stage":"Texturing",      "cause":"Pyramid size non-uniform / too large","effect":"High front reflection loss → low Isc",               "action":"Check KOH/IPA concentration, temperature, time",        "sev":"high"},
    {"param":"Isc","stage":"PECVD",          "cause":"SiNx refractive index mismatch",      "effect":"Suboptimal ARC → increased reflection loss",         "action":"Measure n@632nm, adjust SiH4/NH3 ratio",                "sev":"medium"},
    {"param":"Isc","stage":"Metallization",  "cause":"Front finger width > 35 μm",           "effect":"Shading loss increases with wider fingers",          "action":"Check screen print setup, squeegee pressure",           "sev":"medium"},
    {"param":"FF", "stage":"Diffusion",      "cause":"Dead layer formation (heavy doping)", "effect":"Carrier collection loss near surface",               "action":"Reduce POCl3 flow, check emitter sheet resistance",     "sev":"high"},
    {"param":"FF", "stage":"Laser Ablation", "cause":"Incomplete LCO ablation",             "effect":"High contact resistance at rear side",               "action":"Check laser power/speed, inspect under microscope",     "sev":"high"},
    {"param":"FF", "stage":"Metallization",  "cause":"Belt speed variation > 0.2 cm/min",   "effect":"Uneven thermal dose, poor Ag sintering",             "action":"Calibrate belt speed, check motor control",             "sev":"medium"},
    {"param":"FF", "stage":"Metallization",  "cause":"Peak firing temp < 750°C",            "effect":"Incomplete Ag-Si alloying → high contact resistance","action":"Increase peak temp setpoint, verify thermocouple",      "sev":"high"},
    {"param":"FF", "stage":"Metallization",  "cause":"Peak firing temp > 850°C",            "effect":"Ag over-sintering, junction damage",                 "action":"Reduce peak temp setpoint",                            "sev":"high"},
    {"param":"Rs", "stage":"Diffusion",      "cause":"Non-uniform doping profile",          "effect":"Lateral resistance increase across emitter",         "action":"Check furnace temp uniformity, boat loading",           "sev":"medium"},
    {"param":"Rs", "stage":"Laser Ablation", "cause":"Laser power / focus out of range",    "effect":"Silicon damage → contact resistance spike",          "action":"Check laser beam profile, measure contact resistance",  "sev":"high"},
    {"param":"Rs", "stage":"Metallization",  "cause":"Ag paste over-sintering",             "effect":"Ag balling → discontinuous contact, high Rs",        "action":"Lower peak temp, check paste lot",                     "sev":"high"},
    {"param":"Rs", "stage":"Metallization",  "cause":"Peak firing temp < 750°C",            "effect":"Incomplete glass frit → poor Ag-Si contact",         "action":"Increase peak temp, check firing profile",             "sev":"high"},
    {"param":"Rsh","stage":"Texturing",      "cause":"Surface contamination (metal ions)",  "effect":"Shunt paths at pyramid valleys",                     "action":"Check HF/HCl cleaning, DI water conductivity",         "sev":"high"},
    {"param":"Rsh","stage":"Passivation",    "cause":"Pinholes in passivation layer",       "effect":"Local shunting through passivation",                 "action":"Check PECVD uniformity, EL imaging",                   "sev":"high"},
    {"param":"Rsh","stage":"Laser Ablation", "cause":"Ablation line width > 40 μm",         "effect":"Reduced passivated area → local shunting",           "action":"Reduce laser spot size, check focus",                  "sev":"medium"},
    {"param":"Rsh","stage":"Metallization",  "cause":"Paste bleeding through LCO lines",    "effect":"Al/Ag paste shunts junction at rear",                "action":"Check paste viscosity, screen tension, print speed",   "sev":"high"},
    {"param":"Eta","stage":"Texturing",      "cause":"IPA concentration out of spec",       "effect":"Uneven pyramid → optical & electrical losses",       "action":"Check IPA level, refresh bath",                        "sev":"medium"},
    {"param":"Eta","stage":"PECVD",          "cause":"SiNx thickness non-uniformity > 5%",  "effect":"Color mura, optical loss variation",                 "action":"Check PECVD gas distribution, boat centering",         "sev":"low"},
    {"param":"Eta","stage":"Metallization",  "cause":"Overall process drift",               "effect":"Cumulative efficiency loss",                         "action":"Run SPC on all upstream parameters",                   "sev":"medium"},
    {"param":"Pmpp","stage":"Metallization", "cause":"High Rs combined with low FF",         "effect":"Power output below target (P=Voc×Isc×FF)",          "action":"Address Rs and FF root causes first",                  "sev":"high"},
    {"param":"Pmpp","stage":"Diffusion",     "cause":"Emitter quality degradation",          "effect":"Reduced Voc × Isc product → lower Pmpp",            "action":"Review diffusion and passivation process",             "sev":"medium"},
    {"param":"Jsc", "stage":"Texturing",     "cause":"Pyramid size non-uniform",             "effect":"Reflection loss → reduced photocurrent density",     "action":"Check texture bath conditions",                        "sev":"high"},
    {"param":"Jsc", "stage":"PECVD",         "cause":"SiNx refractive index mismatch",       "effect":"ARC not optimised → extra reflection",              "action":"Adjust SiH4/NH3 ratio for target n=2.0",              "sev":"medium"},
]

# ================================================================
#  RCA ENGINE
# ================================================================
def run_rca(row):
    sr = {"high":2,"medium":1,"low":0}
    alarms, causes = [], []
    for p, t in PARAMS_META.items():
        val = pd.to_numeric(row.get(p), errors="coerce")
        if pd.isna(val): continue
        if val < t["low"]:
            alarms.append({"param":p,"value":float(val),"status":"low",
                "dev":round((t["low"]-val)/max(abs(t["low"]),1e-9)*100,2)})
            causes += [c for c in CAUSES if c["param"]==p]
        elif val > t["high"]:
            alarms.append({"param":p,"value":float(val),"status":"high",
                "dev":round((val-t["high"])/max(abs(t["high"]),1e-9)*100,2)})
            causes += [c for c in CAUSES if c["param"]==p]
    seen, uniq = set(), []
    for c in causes:
        k=(c["param"],c["cause"])
        if k not in seen: seen.add(k); uniq.append(c)
    uniq.sort(key=lambda c:-sr.get(c["sev"],0))
    top = max((c["sev"] for c in uniq), key=lambda s:sr[s], default="ok") if uniq else "ok"
    return {"alarms":alarms,"causes":uniq,"top":top}

# ================================================================
#  DATABASE
# ================================================================
@st.cache_resource(show_spinner=False)
def get_conn():
    return mysql.connector.connect(**DB)

def safe_conn(c):
    try:
        if not c.is_connected(): c.reconnect(attempts=3,delay=1)
    except Exception: st.cache_resource.clear()
    return c

@st.cache_data(ttl=30, show_spinner=False)
def load_data(_conn, hours, equip, limit):
    w = [f"f_check_time >= NOW() - INTERVAL {int(hours)} HOUR"]
    if equip and equip != "All":
        w.append(f"f_equipment_name = '{equip}'")
    q = f"""SELECT f_equipment_name AS Equipment_Name,f_bin AS Bin,
        f_check_time AS Check_Time,f_shift_code AS Shift,
        f_wafer_id AS Wafer_ID,f_lot AS Lot,
        f_eta AS Eta,f_uoc AS Voc,f_isc AS Isc,f_ff AS FF,
        f_rs AS Rs,f_rsh AS Rsh,f_pmpp AS Pmpp,f_jsc AS Jsc
        FROM `{TABLE}` WHERE {" AND ".join(w)}
        ORDER BY f_check_time DESC LIMIT {int(limit)}"""
    t0 = time.time()
    df = pd.read_sql(q, _conn)
    elapsed = round(time.time()-t0,2)
    for p in PARAMS:
        if p in df.columns: df[p] = pd.to_numeric(df[p],errors="coerce")
    if "Check_Time" in df.columns:
        df["Check_Time"] = pd.to_datetime(df["Check_Time"],errors="coerce")
    return df, elapsed

@st.cache_data(ttl=120, show_spinner=False)
def load_equip(_conn):
    cur = _conn.cursor()
    cur.execute(f"SELECT DISTINCT f_equipment_name FROM `{TABLE}` ORDER BY 1")
    r = cur.fetchall(); cur.close()
    return ["All"] + [x[0] for x in r if x[0]]

# ================================================================
#  SESSION STATE
# ================================================================
if "sel" not in st.session_state: st.session_state.sel = 0

# ================================================================
#  SIDEBAR (settings only — all filters are in header)
# ================================================================
with st.sidebar:
    st.markdown("### ⚙️ Settings")
    auto_on  = st.checkbox("⚡ Auto-refresh", value=True)
    auto_sec = st.selectbox("Interval",[10,30,60],index=1,
        format_func=lambda s:f"Every {s}s", disabled=not auto_on)
    st.divider()
    st.markdown("**Edit Thresholds**")
    for p,t in PARAMS_META.items():
        c1,c2 = st.columns(2)
        PARAMS_META[p]["low"]  = c1.number_input(f"{p} Lo",value=float(t["low"]), step=0.001,format="%.3f",key=f"lo_{p}")
        PARAMS_META[p]["high"] = c2.number_input(f"{p} Hi",value=float(t["high"]),step=0.001,format="%.3f",key=f"hi_{p}")
    if st.button("🔄 Refresh", use_container_width=True):
        st.cache_data.clear(); st.rerun()

if auto_on:
    try:
        from streamlit_autorefresh import st_autorefresh
        st_autorefresh(interval=auto_sec*1000, key="ar")
    except ImportError: pass

# ================================================================
#  CONNECT
# ================================================================
try:
    conn = safe_conn(get_conn()); db_ok = True
except Exception: db_ok = False; conn = None

try:    elist = load_equip(conn) if db_ok else ["All"]
except: elist = ["All"]

# ================================================================
#  HEADER ROW  (sticky via CSS)
# ================================================================
st.markdown('<div class="dash-hdr">', unsafe_allow_html=True)
h1,h2,h3,h4,h5,h6,h7 = st.columns([0.4,2.2,1.2,1,0.9,1,1.2])

with h1:
    st.markdown('<div class="dash-logo" style="margin-top:2px">☀</div>', unsafe_allow_html=True)
with h2:
    st.markdown(
        '<div class="dash-title">Solar Cell IV — Real-Time RCA</div>'
        f'<div class="dash-sub">{DB["database"]} · {TABLE}</div>',
        unsafe_allow_html=True)
with h3:
    sel_equip = st.selectbox("Equipment", elist, label_visibility="collapsed", key="he")
with h4:
    sel_shift = st.selectbox("Shift",["All","A","B","C","D"], label_visibility="collapsed", key="hs")
with h5:
    sel_hours = st.selectbox("Window",[1,2,4,8,12,24],index=3,
        format_func=lambda h:f"Last {h}h", label_visibility="collapsed", key="hh")
with h6:
    sel_limit = st.selectbox("Limit",[100,200,500,1000],index=1,
        format_func=lambda n:f"{n} rows", label_visibility="collapsed", key="hl")
with h7:
    if db_ok:
        st.markdown(f'<div style="padding-top:6px"><span class="dot-live"></span>'
            f'<span class="status-lbl" style="color:#40c057">LIVE</span>'
            f'<div style="font-size:9px;color:var(--muted);font-family:IBM Plex Mono,monospace;margin-top:2px">'
            f'{datetime.now().strftime("%H:%M:%S")}</div></div>', unsafe_allow_html=True)
    else:
        st.markdown('<div style="padding-top:6px"><span class="dot-dead"></span>'
            '<span class="status-lbl" style="color:#868e96">OFFLINE</span></div>',
            unsafe_allow_html=True)

st.markdown('</div>', unsafe_allow_html=True)

if not db_ok:
    st.error("❌ Cannot connect to database."); st.stop()

# ================================================================
#  LOAD + RCA
# ================================================================
try:
    df, load_time = load_data(conn, sel_hours, sel_equip, sel_limit)
except Exception as e:
    st.error(f"❌ Query failed: `{e}`"); st.stop()

if sel_shift != "All" and "Shift" in df.columns:
    df = df[df["Shift"]==sel_shift]
if df.empty:
    st.warning("⚠️ No data for selected filters."); st.stop()

# RCA on every row
rca_list         = [run_rca(row) for _,row in df.iterrows()]
df["_rca"]       = rca_list
df["_nalarms"]   = [len(r["alarms"])  for r in rca_list]
df["_aparams"]   = [",".join(a["param"] for a in r["alarms"]) for r in rca_list]
df["_topsev"]    = [r["top"]          for r in rca_list]

alarm_df   = df[df["_nalarms"]>0]
alarm_rate = len(alarm_df)/max(len(df),1)*100

# ================================================================
#  KPI CARDS  (8 cards, exact gauge bar style)
# ================================================================
kpi_cols = st.columns(8)
for col,(p,t) in zip(kpi_cols,PARAMS_META.items()):
    if p not in df.columns:
        col.markdown(f'<div class="kpi-card"><div class="kpi-label {t["css"]}">{t["lbl"]}</div>'
                     f'<div class="kpi-val">—</div><div class="kpi-sub">{t["unit"]}</div></div>',
                     unsafe_allow_html=True); continue
    vals   = df[p].dropna()
    if vals.empty:
        col.markdown(f'<div class="kpi-card"><div class="kpi-label {t["css"]}">{t["lbl"]}</div>'
                     f'<div class="kpi-val">—</div><div class="kpi-sub">{t["unit"]}</div></div>',
                     unsafe_allow_html=True); continue
    latest  = float(vals.iloc[0])
    avg     = float(vals.mean())
    span    = t["high"] - t["low"]
    pct     = max(0,min(100,(latest-t["low"])/span*100)) if span>0 else 50
    alarm   = latest<t["low"] or latest>t["high"]
    n_al    = int(((vals<t["low"])|(vals>t["high"])).sum())
    bar_col = "#ff6b6b" if alarm else t["col"]
    vc      = "kpi-val bad" if alarm else "kpi-val"
    icon    = f'<span style="color:var(--bad)">⚠ {n_al}</span>' if alarm else '<span style="color:var(--ok)">✓</span>'
    hi_str  = str(t["high"]) if t["high"]<9999 else "—"

    col.markdown(f"""<div class="kpi-card" style="border-color:{t['col']}22">
      <div style="display:flex;justify-content:space-between;align-items:center">
        <span class="kpi-label {t['css']}">{t['lbl']}</span>
        <span style="font-size:10px">{icon}</span>
      </div>
      <div class="{vc}">{latest:.{t['dp']}f}</div>
      <div class="kpi-sub">{t['unit']} · avg {avg:.{t['dp']}f}</div>
      <div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%;background:{bar_col}"></div></div>
      <div class="bar-range"><span>{t['low']}</span><span>{hi_str}</span></div>
    </div>""", unsafe_allow_html=True)

st.markdown('<div style="height:6px"></div>', unsafe_allow_html=True)

# ================================================================
#  MID ROW: Feed (left) | RCA (right)
# ================================================================
feed_col, rca_col = st.columns([1, 2])

# ── FEED ────────────────────────────────────────────────────────
with feed_col:
    feed_inner = ""
    for i,(_, row) in enumerate(df.head(80).iterrows()):
        r        = row["_rca"]
        has_hi   = r["top"]=="high"
        has_al   = len(r["alarms"])>0
        dot_col  = "#ff6b6b" if has_hi else ("#fcc419" if has_al else "#40c057")
        row_cls  = "frow hi" if has_hi else ("frow md" if has_al else "frow")
        sel_cls  = " sel" if i==st.session_state.sel else ""
        eta_s    = f"{float(row['Eta']):.2f}" if pd.notna(row.get('Eta')) else "—"
        ts_s     = str(row.get('Check_Time',''))[-8:] if pd.notna(row.get('Check_Time')) else "—"
        equip_s  = str(row.get('Equipment_Name','—'))
        bin_s    = str(row.get('Bin','—'))
        shift_s  = str(row.get('Shift',''))
        pills    = "".join(
            f'<span class="apill {PARAMS_META[a["param"]]["css"]}">'
            f'{PARAMS_META[a["param"]]["lbl"]}{"↓" if a["status"]=="low" else "↑"}</span>'
            for a in r["alarms"])
        feed_inner += (f'<div class="{row_cls}{sel_cls}">'
            f'<div class="frow-l"><span class="fdot" style="background:{dot_col}"></span>'
            f'<div><div class="fcell">{equip_s}</div>'
            f'<div class="fsub">Bin {bin_s} · η {eta_s}% · {shift_s}</div></div></div>'
            f'<div class="frow-r">{pills}<span class="ts">{ts_s}</span></div></div>')

    st.markdown(f"""<div class="panel" style="padding:12px">
      <div class="feed-hdr2">
        <span class="feed-title">Live Feed</span>
        <span class="feed-count">{len(df)} cells</span>
      </div>
      <div style="overflow-y:auto;max-height:460px">{feed_inner}</div>
    </div>""", unsafe_allow_html=True)

    # Row selector
    new_sel = st.number_input("Select row for RCA (0 = latest)",
        min_value=0, max_value=max(0,len(df)-1),
        value=st.session_state.sel, key="rowsel")
    if int(new_sel) != st.session_state.sel:
        st.session_state.sel = int(new_sel); st.rerun()

# ── RCA ─────────────────────────────────────────────────────────
with rca_col:
    sr = df.iloc[min(st.session_state.sel, len(df)-1)]
    rca = sr["_rca"]
    equip_d = str(sr.get('Equipment_Name','—'))
    wafer_d = str(sr.get('Wafer_ID','—'))
    lot_d   = str(sr.get('Lot','—'))
    bin_d   = str(sr.get('Bin','—'))
    ts_d    = str(sr.get('Check_Time',''))[:19]
    n_al    = len(rca["alarms"])

    # Alarm bar
    if not rca["alarms"]:
        abar = '<span class="ok-pill">✓ All parameters within spec</span>'
    else:
        abar = "".join(
            f'<span class="alarm-pill {PARAMS_META[a["param"]]["css"]}">'
            f'{PARAMS_META[a["param"]]["lbl"]} {"▼ LOW" if a["status"]=="low" else "▲ HIGH"} '
            f'<span style="opacity:.6">{a["dev"]}%</span></span>'
            for a in rca["alarms"])

    # Cause cards
    if not rca["causes"]:
        chtml = '<div style="text-align:center;padding:32px 0;color:var(--muted)"><div style="font-size:24px;margin-bottom:6px">✅</div><p style="font-size:11px">No root causes triggered</p></div>'
    else:
        chtml = ""
        for c in rca["causes"]:
            t2 = PARAMS_META[c["param"]]
            chtml += f"""<div class="cause-card sev-{c['sev']}">
              <div class="ctop"><div class="cleft">
                <span class="ptag {t2['css']}">{t2['lbl']}</span>
                <span style="color:var(--muted);font-size:11px">→</span>
                <span style="font-size:11px;font-weight:500;color:var(--white)">{c['stage']}</span>
              </div><span class="sev-badge {c['sev']}">{c['sev'].upper()}</span></div>
              <div class="cause-title">⚠ {c['cause']}</div>
              <div class="cause-effect">Effect: {c['effect']}</div>
              <div class="cause-action">🔧 {c['action']}</div>
            </div>"""

    st.markdown(f"""<div class="panel" style="padding:12px">
      <div class="rca-header">
        <span class="rca-title">Root Cause Analysis</span>
        <div style="display:flex;gap:6px;align-items:center">
          <span class="rca-meta">{equip_d} · Wafer {wafer_d} · Lot {lot_d} · Bin {bin_d} · {ts_d}</span>
          <span class="alarm-badge">{n_al} alarm{'s' if n_al!=1 else ''}</span>
        </div>
      </div>
      <div class="alarm-bar">{abar}</div>
      <div style="overflow-y:auto;max-height:400px">{chtml}</div>
    </div>""", unsafe_allow_html=True)

# ================================================================
#  SPARKLINE TRENDS ROW
# ================================================================
def sparkline_fig(vals, col_hex, W=110, H=34):
    if len(vals) < 2: return None
    mn,mx = min(vals),max(vals); rng = mx-mn or 1
    pad=3
    xs = [pad + i/(len(vals)-1)*(W-pad*2) for i in range(len(vals))]
    ys = [H - pad - (v-mn)/rng*(H-pad*2) for v in vals]
    # parse hex → rgba fill
    r2 = int(col_hex[1:3],16); g2 = int(col_hex[3:5],16); b2 = int(col_hex[5:7],16)
    fill_col = f"rgba({r2},{g2},{b2},0.15)"
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines",
        line=dict(color=col_hex,width=1.5),
        fill="tozeroy", fillcolor=fill_col, showlegend=False))
    fig.add_trace(go.Scatter(x=[xs[-1]], y=[ys[-1]], mode="markers",
        marker=dict(color=col_hex,size=5), showlegend=False))
    fig.update_layout(
        margin=dict(l=0,r=0,t=0,b=0), height=H,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False,range=[0,W]),
        yaxis=dict(visible=False,range=[-2,H+2]))
    return fig

spark_data = []
for p,t in PARAMS_META.items():
    if p not in df.columns: continue
    vs   = df[p].dropna().head(30).tolist()[::-1]
    last = vs[-1] if vs else None
    al   = (last<t["low"] or last>t["high"]) if last is not None else False
    spark_data.append((p, t, vs, last, al))

ts_now = datetime.now().strftime("%H:%M:%S")
st.markdown(f"""<div class="spark-wrap">
  <div class="spark-hdr">
    <span class="spark-section-title">Parameter Trends — Last 30 Cells</span>
    <span class="spark-ts">Updated {ts_now} · {load_time}s load</span>
  </div>""", unsafe_allow_html=True)

scols = st.columns(len(spark_data))
for col,(p, t, vs, last, al) in zip(scols, spark_data):
    val_str = f"{last:.{t['dp']}f}" if last is not None else "—"
    val_cls = "spark-val alarm" if al else "spark-val"
    col.markdown(
        f'<div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:3px">'
        f'<span class="spark-label {t["css"]}">{t["lbl"]}</span>'
        f'<span class="{val_cls}">{val_str}</span></div>',
        unsafe_allow_html=True)
    if len(vs) >= 2:
        fig = sparkline_fig(vs, t["col"])
        if fig:
            col.plotly_chart(fig, use_container_width=True, config={"displayModeBar":False})
    col.markdown(f'<div class="spark-unit">{t["unit"]}</div>', unsafe_allow_html=True)

st.markdown('</div>', unsafe_allow_html=True)

# ================================================================
#  STATS BAR
# ================================================================
rc  = "stat-val bad" if alarm_rate>10 else ("stat-val warn" if alarm_rate>5 else "stat-val ok")
avg = lambda k,d: f"{df[k].dropna().mean():.{d}f}" if k in df.columns and df[k].notna().any() else "—"

st.markdown(f"""<div class="stats-bar">
  <div class="stat"><span class="stat-lbl">Total Cells</span>
    <span class="stat-val">{len(df):,}</span></div>
  <div class="sdiv"></div>
  <div class="stat"><span class="stat-lbl">Alarm Cells</span>
    <span class="stat-val warn">{len(alarm_df):,}</span></div>
  <div class="sdiv"></div>
  <div class="stat"><span class="stat-lbl">Alarm Rate</span>
    <span class="{rc}">{alarm_rate:.1f}%</span></div>
  <div class="sdiv"></div>
  <div class="stat"><span class="stat-lbl">🔴 High</span>
    <span class="stat-val bad">{len(df[df['_topsev']=='high']):,}</span></div>
  <div class="sdiv"></div>
  <div class="stat"><span class="stat-lbl">Avg Eta (%)</span>
    <span class="stat-val ok">{avg('Eta',3)}</span></div>
  <div class="sdiv"></div>
  <div class="stat"><span class="stat-lbl">Avg Voc (V)</span>
    <span class="stat-val">{avg('Voc',4)}</span></div>
  <div class="sdiv"></div>
  <div class="stat"><span class="stat-lbl">Avg FF (%)</span>
    <span class="stat-val">{avg('FF',2)}</span></div>
  <div class="sdiv"></div>
  <div class="stat"><span class="stat-lbl">Avg Pmpp (W)</span>
    <span class="stat-val">{avg('Pmpp',3)}</span></div>
  <div class="sdiv"></div>
  <div class="stat"><span class="stat-lbl">DB Load</span>
    <span class="stat-val" style="font-size:11px">{load_time}s</span></div>
  <div class="sdiv"></div>
  <div class="stat"><span class="stat-lbl">As Of</span>
    <span class="stat-val" style="font-size:11px">{ts_now}</span></div>
</div>""", unsafe_allow_html=True)