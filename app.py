import streamlit as st
import pandas as pd
from datetime import datetime
import glob
import os

from models.scenario import load_scenario
from scheduler.engine import optimize_schedule

# Page Configuration
st.set_page_config(
    page_title="Bus Charging Scheduler",
    page_icon="🚌",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Premium Styling CSS
st.markdown("""
    <style>
        /* Main header and layout styles */
        .main-header {
            font-size: 2.2rem;
            font-weight: 700;
            color: #1E293B;
            margin-bottom: 0.5rem;
        }
        .sub-header {
            font-size: 1.1rem;
            color: #64748B;
            margin-bottom: 2rem;
        }
        
        /* Metric Card styling */
        .metric-card {
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 1.2rem;
            text-align: center;
            box-shadow: 0 1px 3px rgba(0,0,0,0.05);
            transition: transform 0.2s ease;
        }
        .metric-card:hover {
            transform: translateY(-2px);
            border-color: #CBD5E1;
        }
        .metric-label {
            font-size: 0.85rem;
            font-weight: 600;
            color: #64748B;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-bottom: 0.4rem;
        }
        .metric-value {
            font-size: 1.6rem;
            font-weight: 700;
            color: #0F172A;
        }
        
        /* Custom tables and badges */
        .badge {
            padding: 0.25rem 0.6rem;
            border-radius: 6px;
            font-size: 0.8rem;
            font-weight: 600;
        }
        .operator-kpn {
            background-color: #E3F2FD;
            color: #0D47A1;
        }
        .operator-freshbus {
            background-color: #E8F5E9;
            color: #1B5E20;
        }
        .operator-flixbus {
            background-color: #FFF3E0;
            color: #E65100;
        }
        
        /* Spacing utilities */
        .section-title {
            font-size: 1.3rem;
            font-weight: 600;
            color: #334155;
            margin-top: 1.5rem;
            margin-bottom: 1rem;
            border-left: 4px solid #3B82F6;
            padding-left: 0.6rem;
        }
    </style>
""", unsafe_allow_html=True)

# Helper function to format timedelta / datetime to clean strings
def format_time(dt: datetime) -> str:
    return dt.strftime("%H:%M") if dt else "-"

def format_duration(minutes: float) -> str:
    return f"{int(minutes)} min" if minutes > 0 else "0 min"

# Header
st.markdown("<div class='main-header'>🚌 Bus Charging Scheduler & Optimizer</div>", unsafe_allow_html=True)
st.markdown("<div class='sub-header'>A smart coordination platform for managing electric bus fleets, charging queues, and route scheduling constraints.</div>", unsafe_allow_html=True)

# Sidebar - Scenario Selection
st.sidebar.markdown("### ⚙️ Scenario Control Panel")

# Dynamically find scenarios in the data directory
scenario_files = sorted(glob.glob("data/*.json"))
if not scenario_files:
    st.sidebar.error("No scenario files found in the 'data/' folder.")
    st.stop()

scenario_options = [os.path.basename(f).replace(".json", "") for f in scenario_files]
selected_scenario_name = st.sidebar.selectbox(
    "Select Scenario File",
    options=scenario_options,
    index=0
)

# Load scenario data
try:
    scenario = load_scenario(selected_scenario_name)
except Exception as e:
    st.error(f"Error loading scenario: {e}")
    st.stop()

# Sidebar - Tune Weights Reactively
st.sidebar.markdown("### ⚖️ Optimization Soft Weights")
st.sidebar.caption("Tune these parameters to balance scheduler priorities reactively:")
w_ind = st.sidebar.slider("Individual Bus Wait Weight (Penalizes long waits)", 0.0, 5.0, float(scenario.weights.get("individual", 1.0)), 0.5)
w_op = st.sidebar.slider("Operator Fleet Variance Weight (Fairness / Smoothness)", 0.0, 5.0, float(scenario.weights.get("operator", 1.0)), 0.5)
w_ov = st.sidebar.slider("Overall Network Transit Time Weight (Efficiency)", 0.0, 5.0, float(scenario.weights.get("overall", 1.0)), 0.5)

# Override weights in-memory based on UI sliders
scenario.weights["individual"] = w_ind
scenario.weights["operator"] = w_op
scenario.weights["overall"] = w_ov

# Execute Optimization
with st.spinner("Calculating optimal scheduling and charging plan..."):
    plans, timelines, scores = optimize_schedule(scenario)

# Display Key Performance Metrics
st.markdown("<div class='section-title'>📊 Schedule Efficiency & Score Metrics</div>", unsafe_allow_html=True)
c1, c2, c3, c4 = st.columns(4)

total_wait_mins = sum(t.total_wait_min for t in timelines.values())
max_wait_mins = max(t.total_wait_min for t in timelines.values()) if timelines else 0

with c1:
    st.markdown(f"""
        <div class='metric-card'>
            <div class='metric-label'>Total Optimization Score</div>
            <div class='metric-value'>{scores['total']:.2f}</div>
        </div>
    """, unsafe_allow_html=True)
with c2:
    st.markdown(f"""
        <div class='metric-card'>
            <div class='metric-label'>Total Queue Delay</div>
            <div class='metric-value'>{format_duration(total_wait_mins)}</div>
        </div>
    """, unsafe_allow_html=True)
with c3:
    st.markdown(f"""
        <div class='metric-card'>
            <div class='metric-label'>Max Wait Time</div>
            <div class='metric-value'>{format_duration(max_wait_mins)}</div>
        </div>
    """, unsafe_allow_html=True)
with c4:
    st.markdown(f"""
        <div class='metric-card'>
            <div class='metric-label'>Total Network Transit Time</div>
            <div class='metric-value'>{format_duration(scores['overall'])}</div>
        </div>
    """, unsafe_allow_html=True)

# Main Navigation Tabs
tab_bus, tab_station, tab_input = st.tabs([
    "📅 Per-Bus Timetable",
    "⚡ Per-Station Charging Queues",
    "📥 Raw Scenario Input"
])

# ----------------------------------------------------
# TAB 1: PER-BUS TIMETABLE
# ----------------------------------------------------
with tab_bus:
    st.markdown("<div class='section-title'>Bus Schedule & Detailed Timelines</div>", unsafe_allow_html=True)
    
    # 1. Build Summary Table
    summary_data = []
    for bus in scenario.buses:
        tl = timelines[bus.id]
        plan = plans[bus.id]
        
        # Calculate transit time (mins)
        transit_time = (tl.arrival_time - bus.departure_time).total_seconds() / 60.0
        
        summary_data.append({
            "Bus ID": bus.id,
            "Operator": bus.operator,
            "Origin": bus.origin,
            "Destination": bus.destination,
            "Scheduled Depart": format_time(bus.departure_time),
            "Actual Arrival": format_time(tl.arrival_time),
            "Transit Time": format_duration(transit_time),
            "Wait Time": format_duration(tl.total_wait_min),
            "Charging Plan": ", ".join(plan.charging_stations) if plan.charging_stations else "None (Direct)"
        })
        
    df_summary = pd.DataFrame(summary_data)
    
    # Styling pandas dataframe
    def style_operator(val):
        if val == "kpn":
            return 'color: #0D47A1; font-weight: bold;'
        elif val == "freshbus":
            return 'color: #1B5E20; font-weight: bold;'
        elif val == "flixbus":
            return 'color: #E65100; font-weight: bold;'
        return ''
        
    styled_df = df_summary.style.map(style_operator, subset=['Operator'])
    st.dataframe(styled_df, use_container_width=True, hide_index=True)
    
    # 2. Detailed Event Log Expanders
    st.markdown("<div class='section-title'>Detailed Chronological Event Log (Expand to view)</div>", unsafe_allow_html=True)
    
    for bus in sorted(scenario.buses, key=lambda b: (b.departure_time, b.id)):
        tl = timelines[bus.id]
        plan = plans[bus.id]
        
        expander_label = f"🚌 {bus.id} ({bus.operator.upper()}) | {bus.origin} → {bus.destination} | Depart: {format_time(bus.departure_time)} | Arrive: {format_time(tl.arrival_time)} | Wait: {format_duration(tl.total_wait_min)}"
        
        with st.expander(expander_label):
            event_log = []
            for ev in tl.events:
                # Color code battery charge status
                soc_status = f"{int(ev.battery_soc_km)} km"
                if ev.battery_soc_km <= 20:
                    soc_status += " ⚠️ (Critical)"
                elif ev.battery_soc_km <= 50:
                    soc_status += " 🟡 (Low)"
                else:
                    soc_status += " 🟢"
                    
                event_log.append({
                    "Time": format_time(ev.time),
                    "Event": ev.event_type,
                    "Location": ev.location,
                    "Battery Range Left": soc_status
                })
            st.table(pd.DataFrame(event_log))

# ----------------------------------------------------
# TAB 2: PER-STATION CHARGING QUEUES
# ----------------------------------------------------
with tab_station:
    st.markdown("<div class='section-title'>Station Charging History & Queue Sequences</div>", unsafe_allow_html=True)
    
    # Identify stations that are charging stations
    charging_stations = [n for n in scenario.route.nodes if n.type == "charging_station"]
    
    # Create columns or selector for stations
    station_select = st.segmented_control(
        "Select Charging Station to View Queue",
        options=[s.id for s in charging_stations],
        default=charging_stations[0].id if charging_stations else None
    )
    
    if station_select:
        # Find charging events at the selected station
        station_events = []
        for bus_id, tl in timelines.items():
            bus = next(b for b in scenario.buses if b.id == bus_id)
            
            # Find ARRIVE, START_CHARGE, and END_CHARGE at this station
            arr_time = None
            start_time = None
            end_time = None
            arrival_soc = None
            
            for ev in tl.events:
                if ev.location == station_select:
                    if ev.event_type == "ARRIVE":
                        arr_time = ev.time
                        arrival_soc = ev.battery_soc_km
                    elif ev.event_type == "START_CHARGE":
                        start_time = ev.time
                    elif ev.event_type == "END_CHARGE":
                        end_time = ev.time
            
            if start_time:
                wait_min = (start_time - arr_time).total_seconds() / 60.0 if arr_time else 0
                station_events.append({
                    "Bus ID": bus_id,
                    "Operator": bus.operator,
                    "Arrival Time": arr_time,
                    "Start Charging": start_time,
                    "End Charging": end_time,
                    "Arrival SoC": f"{int(arrival_soc)} km" if arrival_soc is not None else "-",
                    "Queue Delay": format_duration(wait_min),
                    "_sort_time": start_time
                })
                
        if station_events:
            # Sort by when charging started
            df_station = pd.DataFrame(station_events).sort_values("_sort_time")
            # Add sequence number
            df_station.insert(0, "Charging Sequence", range(1, len(df_station) + 1))
            
            # Format times
            df_station["Arrival Time"] = df_station["Arrival Time"].apply(format_time)
            df_station["Start Charging"] = df_station["Start Charging"].apply(format_time)
            df_station["End Charging"] = df_station["End Charging"].apply(format_time)
            
            # Drop private sort column
            df_station = df_station.drop(columns=["_sort_time"])
            
            st.dataframe(
                df_station.style.map(style_operator, subset=['Operator']),
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info(f"No buses scheduled to charge at Station {station_select} in this scenario.")

# ----------------------------------------------------
# TAB 3: RAW SCENARIO INPUT
# ----------------------------------------------------
with tab_input:
    st.markdown("<div class='section-title'>Input Settings & Weights</div>", unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Configuration Constants**")
        config_data = {
            "Parameter": [
                "Max Battery Range", 
                "Charging duration (to full)", 
                "Average Bus Speed"
            ],
            "Value": [
                f"{scenario.config.get('battery_range_km', 240)} km",
                f"{scenario.config.get('charging_duration_min', 25)} minutes",
                f"{scenario.config.get('bus_speed_kmh', 60)} km/h"
            ]
        }
        st.table(pd.DataFrame(config_data))
        
    with col2:
        st.markdown("**Optimization Weights (Soft Rules)**")
        weights_data = {
            "Metric Rule": ["Individual Bus Wait", "Operator Fleet Smoothness (Std Dev)", "Overall Network Transit Time"],
            "Weight value": [w_ind, w_op, w_ov]
        }
        st.table(pd.DataFrame(weights_data))
        
    # Route Nodes Table
    st.markdown("<div class='section-title'>Route Node Sequence & Capacities</div>", unsafe_allow_html=True)
    route_nodes = []
    nodes = scenario.route.nodes
    distances = scenario.route.distances
    
    for i, node in enumerate(nodes):
        dist_to_next = f"{distances[i]} km" if i < len(distances) else "Destination endpoint"
        route_nodes.append({
            "Node ID": node.id,
            "Type": node.type.upper().replace("_", " "),
            "Chargers Available": node.chargers if node.type == "charging_station" else "-",
            "Distance to Next Node": dist_to_next
        })
    st.table(pd.DataFrame(route_nodes))
    
    # Buses Schedule Input Table
    st.markdown("<div class='section-title'>Buses Dispatch Schedule (Original Input)</div>", unsafe_allow_html=True)
    input_buses = []
    for bus in scenario.buses:
        input_buses.append({
            "Bus ID": bus.id,
            "Operator": bus.operator,
            "Origin Depot": bus.origin,
            "Destination Depot": bus.destination,
            "Departure Time": format_time(bus.departure_time)
        })
    st.dataframe(
        pd.DataFrame(input_buses).style.map(style_operator, subset=['Operator']),
        use_container_width=True,
        hide_index=True
    )
