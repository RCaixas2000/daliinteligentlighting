import math
import time
from collections import deque
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="LumiSpace SCADA", layout="wide")

st.markdown("""
<style>
html, body, [class*="css"] {background-color:#06111f; color:#e5eefc;}
.block-container {padding-top: 0.7rem; padding-bottom: 1rem; max-width: 1600px;}
[data-testid="stMetricValue"] {color: #f8fafc;}
[data-testid="stMetricLabel"] {color: #93c5fd;}
[data-testid="stSidebar"] {background: linear-gradient(180deg, #081726 0%, #0d2136 100%);}
[data-testid="stDataFrame"] {background-color:#0b1220;}
h1, h2, h3 {color:#f8fafc;}
</style>
""", unsafe_allow_html=True)

SCENARIOS = {
    "Open Space": {
        "rooms": [
            {"name": "Open Office", "x": 0, "y": 0, "w": 12, "h": 8,
             "zones": [
                 {"id": "OO-Z1", "x0": 0, "x1": 4, "y0": 4, "y1": 8},
                 {"id": "OO-Z2", "x0": 4, "x1": 8, "y0": 4, "y1": 8},
                 {"id": "OO-Z3", "x0": 8, "x1": 12, "y0": 4, "y1": 8},
                 {"id": "OO-Z4", "x0": 0, "x1": 4, "y0": 0, "y1": 4},
                 {"id": "OO-Z5", "x0": 4, "x1": 8, "y0": 0, "y1": 4},
                 {"id": "OO-Z6", "x0": 8, "x1": 12, "y0": 0, "y1": 4},
             ],
             "cameras": [
                 {"id": "C1", "x": 0.8, "y": 7.2, "fov": 100, "range": 9.5, "angle": -20},
                 {"id": "C2", "x": 11.2, "y": 7.2, "fov": 100, "range": 9.5, "angle": 200},
             ],
             "spawn": [(2.2,1.4,0.10,0.07),(9.4,5.8,-0.08,-0.05),(6.0,2.2,0.07,0.05)]}
        ],
        "zone_power": 0.42,
    },
    "Escritório + Corredor": {
        "rooms": [
            {"name": "Escritório", "x": 0, "y": 0, "w": 8, "h": 6,
             "zones": [
                 {"id": "E-Z1", "x0": 0, "x1": 4, "y0": 3, "y1": 6},
                 {"id": "E-Z2", "x0": 4, "x1": 8, "y0": 3, "y1": 6},
                 {"id": "E-Z3", "x0": 0, "x1": 4, "y0": 0, "y1": 3},
                 {"id": "E-Z4", "x0": 4, "x1": 8, "y0": 0, "y1": 3},
             ],
             "cameras": [{"id": "C1", "x": 0.7, "y": 5.3, "fov": 105, "range": 8.0, "angle": -15}],
             "spawn": [(1.5,1.0,0.10,0.05),(6.4,4.6,-0.08,-0.06)]},
            {"name": "Corredor", "x": 9, "y": 0, "w": 7, "h": 3,
             "zones": [
                 {"id": "C-Z1", "x0": 9, "x1": 11.33, "y0": 0, "y1": 3},
                 {"id": "C-Z2", "x0": 11.33, "x1": 13.66, "y0": 0, "y1": 3},
                 {"id": "C-Z3", "x0": 13.66, "x1": 16, "y0": 0, "y1": 3},
             ],
             "cameras": [{"id": "C2", "x": 12.5, "y": 2.6, "fov": 120, "range": 6.0, "angle": 270}],
             "spawn": [(10.2,1.4,0.09,0.0)]},
        ],
        "zone_power": 0.35,
    },
    "Loja": {
        "rooms": [
            {"name": "Showroom", "x": 0, "y": 0, "w": 14, "h": 8,
             "zones": [
                 {"id": "L-Z1", "x0": 0, "x1": 4.67, "y0": 4, "y1": 8},
                 {"id": "L-Z2", "x0": 4.67, "x1": 9.33, "y0": 4, "y1": 8},
                 {"id": "L-Z3", "x0": 9.33, "x1": 14, "y0": 4, "y1": 8},
                 {"id": "L-Z4", "x0": 0, "x1": 4.67, "y0": 0, "y1": 4},
                 {"id": "L-Z5", "x0": 4.67, "x1": 9.33, "y0": 0, "y1": 4},
                 {"id": "L-Z6", "x0": 9.33, "x1": 14, "y0": 0, "y1": 4},
             ],
             "cameras": [
                 {"id": "C1", "x": 1.0, "y": 7.2, "fov": 95, "range": 10.0, "angle": -15},
                 {"id": "C2", "x": 13.0, "y": 7.2, "fov": 95, "range": 10.0, "angle": 195},
             ],
             "spawn": [(2.5,2.0,0.12,0.05),(10.5,5.5,-0.07,-0.04),(7.0,1.4,0.06,0.03)]}
        ],
        "zone_power": 0.50,
    },
}


def build_model(scenario_name):
    scenario = SCENARIOS[scenario_name]
    zones, cameras, people = [], [], []
    pid = 1
    for room in scenario["rooms"]:
        for z in room["zones"]:
            zz = z.copy()
            zz["room"] = room["name"]
            zz["cx"] = (zz["x0"] + zz["x1"]) / 2
            zz["cy"] = (zz["y0"] + zz["y1"]) / 2
            zones.append(zz)
        for c in room["cameras"]:
            cc = c.copy()
            cc["room"] = room["name"]
            cameras.append(cc)
        for sx, sy, vx, vy in room["spawn"]:
            people.append({"id": f"P{pid}", "x": sx, "y": sy, "vx": vx, "vy": vy})
            pid += 1
    max_x = max(r["x"] + r["w"] for r in scenario["rooms"])
    max_y = max(r["y"] + r["h"] for r in scenario["rooms"])
    bounds = [{"x0": r["x"], "x1": r["x"]+r["w"], "y0": r["y"], "y1": r["y"]+r["h"], "name": r["name"]} for r in scenario["rooms"]]
    return scenario, zones, cameras, people, bounds, max_x, max_y


def init_state(force=False):
    if force or "scenario_name" not in st.session_state or st.session_state.scenario_name != scenario_name:
        scenario, zones, cameras, people, bounds, max_x, max_y = build_model(scenario_name)
        st.session_state.scenario_name = scenario_name
        st.session_state.scenario = scenario
        st.session_state.zones = zones
        st.session_state.cameras = cameras
        st.session_state.people = people
        st.session_state.bounds = bounds
        st.session_state.max_x = max_x
        st.session_state.max_y = max_y
        st.session_state.levels = {z["id"]: 0.1 for z in zones}
        st.session_state.energy_kwh = 0.0
        st.session_state.trad_energy_kwh = 0.0
        st.session_state.last_time = time.time()
        st.session_state.history = deque(maxlen=120)
        st.session_state.mode = "Auto"

st.title("LumiSpace SCADA")
st.caption("Simulação visual de visão artificial + iluminação adaptativa com comando virtual KNX/DALI")

with st.sidebar:
    st.header("Configuração")
    scenario_name = st.selectbox("Cenário", list(SCENARIOS.keys()))
    init_state()
    max_people = len(st.session_state.people)
    n_people = st.slider("Pessoas ativas", 0, max_people, max_people)
    daylight = st.slider("Luz natural", 0.0, 0.8, 0.25, 0.05)
    standby = st.slider("Standby", 0.0, 0.3, 0.1, 0.05)
    occupied_level = st.slider("Zona ocupada", 0.5, 1.0, 0.9, 0.05)
    adjacent_level = st.slider("Zona adjacente", 0.1, 0.8, 0.4, 0.05)
    fade = st.slider("Suavização", 0.05, 1.0, 0.25, 0.05)
    speed_gain = st.slider("Velocidade", 0.2, 3.0, 1.0, 0.1)
    auto_run = st.checkbox("Auto-run", True)
    mode = st.radio("Modo", ["Auto", "Manual"], horizontal=True)
    st.session_state.mode = mode
    selected_zone = st.selectbox("Zona manual", [z["id"] for z in st.session_state.zones])
    manual_level = st.slider("Dimming manual", 0.0, 1.0, 0.5, 0.05)
    c1, c2 = st.columns(2)
    step_btn = c1.button("Passo")
    reset_btn = c2.button("Reset")

if reset_btn:
    init_state(force=True)

st.session_state.people = st.session_state.people[:n_people]


def zone_of_point(x, y):
    for z in st.session_state.zones:
        if z["x0"] <= x < z["x1"] and z["y0"] <= y < z["y1"]:
            return z["id"]
    return None


def adjacent(z1, z2):
    a = next(z for z in st.session_state.zones if z["id"] == z1)
    b = next(z for z in st.session_state.zones if z["id"] == z2)
    return abs(a["cx"] - b["cx"]) <= max((a["x1"]-a["x0"]),(b["x1"]-b["x0"]))+0.2 and abs(a["cy"] - b["cy"]) <= max((a["y1"]-a["y0"]),(b["y1"]-b["y0"]))+0.2 and z1 != z2


def camera_detects(cam, p):
    dx = p["x"] - cam["x"]
    dy = p["y"] - cam["y"]
    dist = math.hypot(dx, dy)
    if dist > cam["range"]:
        return False
    angle = math.degrees(math.atan2(dy, dx)) % 360
    center = cam["angle"] % 360
    diff = abs((angle - center + 180) % 360 - 180)
    return diff <= cam["fov"] / 2


def room_for_point(x, y):
    for b in st.session_state.bounds:
        if b["x0"] <= x <= b["x1"] and b["y0"] <= y <= b["y1"]:
            return b
    return st.session_state.bounds[0]


def step_sim(dt):
    for p in st.session_state.people:
        p["x"] += p["vx"] * dt * speed_gain
        p["y"] += p["vy"] * dt * speed_gain
        b = room_for_point(p["x"], p["y"])
        if p["x"] < b["x0"] + 0.3 or p["x"] > b["x1"] - 0.3:
            p["vx"] *= -1
            p["x"] = min(max(p["x"], b["x0"] + 0.3), b["x1"] - 0.3)
        if p["y"] < b["y0"] + 0.3 or p["y"] > b["y1"] - 0.3:
            p["vy"] *= -1
            p["y"] = min(max(p["y"], b["y0"] + 0.3), b["y1"] - 0.3)

    detected = [p for p in st.session_state.people if any(camera_detects(c, p) for c in st.session_state.cameras)]

    target = {z["id"]: max(0.0, standby - daylight * 0.2) for z in st.session_state.zones}
    occupied_zones = []
    for p in detected:
        zid = zone_of_point(p["x"], p["y"])
        if zid:
            occupied_zones.append(zid)
            target[zid] = max(target[zid], max(0.0, occupied_level - daylight))

    for zid in list(target.keys()):
        for oz in occupied_zones:
            if adjacent(zid, oz):
                target[zid] = max(target[zid], max(0.0, adjacent_level - daylight * 0.5))

    if st.session_state.mode == "Manual":
        for zid in target:
            target[zid] = standby
        target[selected_zone] = manual_level

    for zid, t in target.items():
        cur = st.session_state.levels[zid]
        st.session_state.levels[zid] = cur + fade * (t - cur)

    zone_power = st.session_state.scenario["zone_power"]
    p_total = sum(st.session_state.levels[z["id"]] * zone_power for z in st.session_state.zones)
    p_trad = len(st.session_state.zones) * zone_power
    st.session_state.energy_kwh += p_total * dt / 3600.0
    st.session_state.trad_energy_kwh += p_trad * dt / 3600.0
    st.session_state.history.append({"t": time.strftime("%H:%M:%S"), "adaptive_kw": p_total, "traditional_kw": p_trad})
    return detected, p_total, p_trad

now = time.time()
dt = max(0.1, min(now - st.session_state.last_time, 0.6))
st.session_state.last_time = now
if auto_run or step_btn:
    detected, p_total, p_trad = step_sim(dt)
else:
    detected = []
    zone_power = st.session_state.scenario["zone_power"]
    p_total = sum(st.session_state.levels[z["id"]] * zone_power for z in st.session_state.zones)
    p_trad = len(st.session_state.zones) * zone_power

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Potência atual", f"{p_total:.2f} kW")
k2.metric("Tradicional", f"{p_trad:.2f} kW")
k3.metric("Redução", f"{(0 if p_trad==0 else (1-p_total/p_trad)*100):.1f} %")
k4.metric("Detetados", f"{len(detected)} / {len(st.session_state.people)}")
k5.metric("Modo", st.session_state.mode)

fig = go.Figure()
for b in st.session_state.bounds:
    fig.add_shape(type="rect", x0=b['x0'], y0=b['y0'], x1=b['x1'], y1=b['y1'], line=dict(color="#e2e8f0", width=3), fillcolor="rgba(0,0,0,0)")
    fig.add_annotation(x=(b['x0']+b['x1'])/2, y=b['y1']+0.2, text=b['name'], showarrow=False, font=dict(color="#93c5fd", size=14))

for z in st.session_state.zones:
    lvl = st.session_state.levels[z['id']]
    color = f"rgba(255, 215, 0, {0.12 + 0.72*lvl})"
    fig.add_shape(type="rect", x0=z['x0'], y0=z['y0'], x1=z['x1'], y1=z['y1'], line=dict(color="#334155", width=2), fillcolor=color)
    fig.add_annotation(x=z['cx'], y=z['cy'], text=f"{z['id']}<br>{lvl*100:.0f}%", showarrow=False, font=dict(color="white", size=12))

for cam in st.session_state.cameras:
    fig.add_trace(go.Scatter(x=[cam['x']], y=[cam['y']], mode='markers+text', text=[cam['id']], textposition='top center', marker=dict(size=14, color='#22d3ee', symbol='diamond'), name=cam['id']))

for p in st.session_state.people:
    is_det = any(dp['id'] == p['id'] for dp in detected)
    fig.add_trace(go.Scatter(x=[p['x']], y=[p['y']], mode='markers+text', text=[p['id']], textposition='top center', marker=dict(size=16, color='#22c55e' if is_det else '#ef4444'), name=p['id']))

fig.update_xaxes(range=[-0.5, st.session_state.max_x + 0.5], visible=False)
fig.update_yaxes(range=[-0.5, st.session_state.max_y + 1.0], visible=False, scaleanchor='x', scaleratio=1)
fig.update_layout(height=600, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor='#06111f', plot_bgcolor='#06111f', showlegend=False)

hist_df = pd.DataFrame(list(st.session_state.history))
fig2 = go.Figure()
if not hist_df.empty:
    fig2.add_trace(go.Scatter(x=hist_df['t'], y=hist_df['adaptive_kw'], mode='lines', name='Adaptativo', line=dict(color='#22c55e', width=3)))
    fig2.add_trace(go.Scatter(x=hist_df['t'], y=hist_df['traditional_kw'], mode='lines', name='Tradicional', line=dict(color='#f59e0b', width=2, dash='dash')))
fig2.update_layout(height=280, margin=dict(l=10, r=10, t=30, b=10), paper_bgcolor='#06111f', plot_bgcolor='#06111f', font=dict(color='white'), legend=dict(font=dict(color='white')))
fig2.update_xaxes(showgrid=False)
fig2.update_yaxes(title='kW', gridcolor='rgba(255,255,255,0.08)')

left, right = st.columns([2.1, 1])
with left:
    st.subheader("Planta e zonas")
    st.plotly_chart(fig, use_container_width=True)
    st.subheader("Potência ao longo do tempo")
    st.plotly_chart(fig2, use_container_width=True)
with right:
    st.subheader("Estado por zona")
    zone_power = st.session_state.scenario["zone_power"]
    df = pd.DataFrame([
        {
            "Zona": z['id'],
            "Sala": z['room'],
            "Dimming %": round(st.session_state.levels[z['id']] * 100, 1),
            "Potência kW": round(st.session_state.levels[z['id']] * zone_power, 3),
            "Comando virtual": int(st.session_state.levels[z['id']] * 254),
        }
        for z in st.session_state.zones
    ])
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.subheader("Energia")
    c1, c2, c3 = st.columns(3)
    c1.metric("Adaptativo", f"{st.session_state.energy_kwh:.3f} kWh")
    c2.metric("Tradicional", f"{st.session_state.trad_energy_kwh:.3f} kWh")
    acc = 0 if st.session_state.trad_energy_kwh == 0 else (1 - st.session_state.energy_kwh / st.session_state.trad_energy_kwh) * 100
    c3.metric("Poupança", f"{acc:.1f} %")
    st.subheader("Cenários de demonstração")
    st.markdown("""
- **Open Space**: mostra seguimento de ocupação em zona ampla.
- **Escritório + Corredor**: mostra várias divisões e transições de ocupação.
- **Loja**: mostra comportamento em espaço comercial com zonas de exposição.
""")

st.subheader("Como demonstrar")
st.markdown("""
1. Começa em **Auto** com 2 ou 3 pessoas e luz natural média.
2. Mostra como cada pessoa ativa a zona local e zonas adjacentes.
3. Passa para **Manual** e força uma zona para demonstrar override de BMS.
4. Muda de cenário para mostrar que a lógica escala para várias divisões.
5. Compara a curva **Adaptativo** com a curva **Tradicional**.
""")

if auto_run:
    time.sleep(0.15)
    st.rerun()