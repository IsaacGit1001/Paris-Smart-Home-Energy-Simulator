
import json
import re
import sys
from pathlib import Path
from datetime import date, datetime, timedelta

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from streamlit_mic_recorder import speech_to_text

# -----------------------------------------
# 1. PROJECT CONFIGURATION
# -----------------------------------------

st.set_page_config(
    page_title="Paris Smart Home Energy Simulator",
    page_icon="🏠",
    layout="wide",
)

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from simulator.household import appliances
from simulator.energy_engine import (
    calculate_interval_energy,
    generate_live_reading,
)
from simulator.energy_manager import analyse_energy
from simulator.occupancy import generate_daily_occupancy
from simulator.weather import generate_daily_weather



# Generate the virtual household's daily occupancy and weather profiles.
# These profiles are used by the LIVE simulation, not the manual scenario sliders.
LIVE_SIMULATION_DATE = date.today()
LIVE_OCCUPANCY_RECORDS = generate_daily_occupancy(LIVE_SIMULATION_DATE)
LIVE_WEATHER_RECORDS = generate_daily_weather(LIVE_SIMULATION_DATE)

LIVE_OCCUPANCY_BY_TIME = {
    record["timestamp"]: record["occupants_at_home"]
    for record in LIVE_OCCUPANCY_RECORDS
}
LIVE_WEATHER_BY_TIME = {
    record["timestamp"]: record["outdoor_temperature_c"]
    for record in LIVE_WEATHER_RECORDS
}


APPLIANCE_NAMES = {
    "refrigerator": "Refrigerator",
    "television": "Television",
    "led_lighting": "LED Lighting",
    "electric_radiator": "Electric Radiators",
    "washing_machine": "Washing Machine",
    "electric_kettle": "Electric Kettle",
    "dishwasher": "Dishwasher",
    "microwave": "Microwave",
    "electric_oven": "Electric Oven",
    "water_heater": "Water Heater",
    "hot_plate_cooker": "Hot Plate Cooker",
    "iron": "Electric Iron",
    "laptop": "Laptop",
    "air_conditioner": "Air Conditioner",
    "hair_dryer": "Hair Dryer"
}

APPLIANCE_COLUMNS = list(APPLIANCE_NAMES)




# -----------------------------------------
# 2. BROWSER TEXT-TO-SPEECH FUNCTION
# -----------------------------------------

def speak_text(message, component_id):
    """Speak a prepared message using the browser's built-in speech engine."""

    safe_message = json.dumps(str(message)).replace(
        "<", "\\u003c"
    )

    html = f"""
    <div style="font-family:Arial;padding:4px">

      <button id="speak-{component_id}"
        style="width:100%;padding:13px;background:#16865B;
        color:white;border:0;border-radius:8px;font-size:16px">
        🔊 Speak Message
      </button>

      <button id="stop-{component_id}"
        style="width:100%;padding:11px;margin-top:8px;
        background:#C0392B;color:white;border:0;
        border-radius:8px;font-size:15px">
        ⏹ Stop Speaking
      </button>

      <p id="status-{component_id}"
        style="text-align:center;color:#666">
        Press the green button to hear the message.
      </p>

    </div>

    <script>

      const message = {safe_message};

      const status =
        document.getElementById('status-{component_id}');

      document.getElementById('speak-{component_id}').onclick =
      function() {{

        if (!('speechSynthesis' in window)) {{

          status.textContent =
            'Speech is not supported in this browser.';

          return;
        }}

        window.speechSynthesis.cancel();

        const speech =
          new SpeechSynthesisUtterance(message);

        speech.lang = 'en-GB';
        speech.rate = 0.95;
        speech.pitch = 1;

        speech.onstart = () =>
          status.textContent = 'Speaking...';

        speech.onend = () =>
          status.textContent = 'Speech completed.';

        speech.onerror = (event) =>
          status.textContent = 'Speech error: ' + event.error;

        window.speechSynthesis.speak(speech);

      }};

      document.getElementById('stop-{component_id}').onclick =
      function() {{

        if ('speechSynthesis' in window) {{
          window.speechSynthesis.cancel();
        }}

        status.textContent = 'Speech stopped.';

      }};

    </script>
    """

    components.html(
        html,
        height=150,
        scrolling=False
    )


# -----------------------------------------
# 3. ENERGY SIMULATION FUNCTION
# -----------------------------------------

def simulate_day(timestamps, temperature, occupants):
    """Use the project's existing household energy engine."""

    records = []

    for timestamp in timestamps:

        record = calculate_interval_energy(
            appliances,
            timestamp,
            occupants,
            temperature
        )

        records.append({
            "timestamp": record["timestamp"],
            "occupants_at_home": record["occupants_at_home"],
            "outdoor_temperature_c": record["outdoor_temperature_c"],
            **record["appliance_energy_kwh"],
            "total_energy_kwh": record["total_energy_kwh"],
        })

    return pd.DataFrame(records)


# -----------------------------------------
# 4. CORRECTED ENERGY ASSISTANT
# -----------------------------------------

def generate_energy_answer(question, df, temperature, occupants):
    """Answer energy questions using the current simulated appliance totals."""

    q = question.lower().strip()
    q = re.sub(r"[^a-z0-9\s]", " ", q)
    q = re.sub(r"\s+", " ", q)

    totals = df[APPLIANCE_COLUMNS].sum()
    total = float(df["total_energy_kwh"].sum())

    heat = float(totals["electric_radiator"])
    heat_share = 100 * heat / total if total > 0 else 0

    # Ignore appliances that are switched off or have zero use.
    active_appliances = totals[totals > 0]

    if total <= 0 or active_appliances.empty:
        return (
            "All appliances are currently switched off or have zero "
            "simulated consumption. Turn on one or more appliances "
            "before comparing their electricity use."
        )

    # -----------------------------------------
    # 1. LOWEST-CONSUMING APPLIANCE QUESTIONS
    # -----------------------------------------

    asks_for_least = any(phrase in q for phrase in [
        "least", "lowest", "smallest amount",
        "uses less", "use less", "using less",
        "consume less", "consumes less",
        "lower consumption", "less electricity",
        "what uses less", "which uses less",
        "what appliance uses less", "which appliance uses less",
    ])

    # "How can I use less electricity?" is a saving-advice
    # question, not a request to rank appliances.

    asks_how_to_save = any(phrase in q for phrase in [
        "how can i", "how do i", "how to",
        "ways to", "tips to", "help me"
    ]) and any(word in q for word in [
        "save", "saving", "reduce", "less", "lower"
    ])

    if asks_for_least and not asks_how_to_save:

        lowest_appliance = active_appliances.idxmin()
        lowest_energy = float(active_appliances.min())
        lowest_share = 100 * lowest_energy / total

        return (
            f"{APPLIANCE_NAMES[lowest_appliance]} has the lowest "
            f"simulated electricity consumption among the appliances "
            f"that are currently ON. It uses {lowest_energy:.2f} kWh "
            f"over the simulated day, which is {lowest_share:.1f}% "
            f"of the household total. This measures total electricity "
            f"use, not energy efficiency per unit of useful work."
        )

    # -----------------------------------------
    # 2. HIGHEST-CONSUMING APPLIANCE QUESTIONS
    # -----------------------------------------

    asks_for_most = any(phrase in q for phrase in [
        "most", "highest", "largest", "biggest",
        "maximum", "greatest", "highest consumption",
        "uses the most", "consumes the most"
    ])

    if asks_for_most:

        highest_appliance = active_appliances.idxmax()
        highest_energy = float(active_appliances.max())
        highest_share = 100 * highest_energy / total

        return (
            f"{APPLIANCE_NAMES[highest_appliance]} has the highest "
            f"simulated electricity consumption among the appliances "
            f"that are currently ON. It uses {highest_energy:.2f} kWh "
            f"over the simulated day, or {highest_share:.1f}% "
            f"of the household total."
        )

    # -----------------------------------------
    # 3. ENERGY-SAVING QUESTIONS
    # -----------------------------------------

    if any(word in q for word in [
        "save", "saving", "reduce", "lower",
        "recommend", "advice", "improve"
    ]) or asks_how_to_save:

        if heat_share >= 50:
            suggestion = (
                "Heating is the largest opportunity in this scenario. "
                "Consider reducing unnecessary heating and heating "
                "only occupied rooms."
            )
        else:
            suggestion = (
                "Review appliances that are left running unnecessarily, "
                "and avoid avoidable use of high-power appliances."
            )

        return (
            f"This scenario uses {total:.2f} kWh over the simulated day. "
            f"Electric radiators account for {heat_share:.1f}% of it. "
            f"{suggestion} These are general suggestions, "
            f"not verified savings."
        )

    # -----------------------------------------
    # 4. HEATING AND TEMPERATURE QUESTIONS
    # -----------------------------------------

    if any(word in q for word in [
        "temperature", "cold", "winter",
        "heating", "radiator", "drop"
    ]):

        return (
            f"At {temperature} degrees Celsius, electric radiators "
            f"use {heat:.2f} kWh, or {heat_share:.1f}% of the "
            f"simulated daily total. In this model, lower outdoor "
            f"temperatures increase radiator demand. Try changing "
            f"the temperature slider to compare scenarios."
        )

    # -----------------------------------------
    # 5. OCCUPANCY QUESTIONS
    # -----------------------------------------

    if any(word in q for word in [
        "occup", "people", "empty",
        "nobody", "home"
    ]):

        return (
            f"The scenario setting is {occupants} occupant(s) at home. "
            f"Occupancy affects selected appliance activities and "
            f"heating demand in this simulation. Try changing the "
            f"occupancy control to compare results."
        )

    # -----------------------------------------
    # 6. GENERAL DAILY CONSUMPTION QUESTIONS
    # -----------------------------------------

    if any(phrase in q for phrase in [
        "daily", "total", "how much",
        "energy", "peak", "average"
    ]):

        return (
            f"The simulated daily total is {total:.2f} kWh. "
            f"The average 15-minute interval uses "
            f"{df['total_energy_kwh'].mean():.3f} kWh, and the "
            f"peak interval uses {df['total_energy_kwh'].max():.3f} kWh."
        )

    return (
        "I can answer questions about which active appliance uses "
        "the most or least electricity, energy-saving ideas, heating, "
        "temperature, occupancy, and daily electricity consumption. "
        "For example: 'Which appliance uses the least electricity?'"
    )


# -----------------------------------------
# 5. LOAD THE EXISTING DATASET
# -----------------------------------------

csv_file = (
    PROJECT / "data" / "paris_household_energy.csv"
)

if not csv_file.exists():

    st.error(
        "Dataset missing. Run python simulator/main.py "
        "from the project folder first."
    )

    st.stop()

data = pd.read_csv(csv_file)

data["timestamp"] = pd.to_datetime(
    data["timestamp"]
)


# -----------------------------------------
# 6. DASHBOARD HEADER
# -----------------------------------------

st.title("🏠 Paris Smart Home Energy Simulator")

st.subheader(
    "Interactive Household Energy Monitoring"
)

st.write(
    "Explore how household occupancy, outdoor "
    "temperature and appliance settings affect "
    "simulated electricity consumption."
)

st.info(
    "This is a simulation. Appliance switches change "
    "the dashboard calculations only; they do not "
    "control real household devices."
)

st.divider()


# -----------------------------------------
# 7. INTERACTIVE SIMULATION CONTROLS
# -----------------------------------------

st.header("Simulation Controls")

left, right = st.columns(2)

with left:

    temperature = st.slider(
        "🌡️ Outdoor Temperature (°C)",
        -5,
        25,
        10,
        1
    )

with right:

    occupants = st.selectbox(
        "👨‍👩‍👧‍👦 Number of Occupants at Home",
        [0, 1, 2, 3, 4],
        index=4
    )


# -----------------------------------------
# 8. APPLIANCE ON/OFF CONTROLS
# -----------------------------------------

st.subheader("🔌 Appliance ON/OFF Controls")

st.write(
    "Switch appliances on or off to see how "
    "the simulated electricity use changes."
)

# Initialise switch values BEFORE creating checkboxes.

for appliance_key in APPLIANCE_NAMES:

    switch_key = f"switch_{appliance_key}"

    if switch_key not in st.session_state:

        st.session_state[switch_key] = True


def set_all_appliances(enabled):
    """
    Update all appliance switches using a callback.

    Streamlit runs this callback before recreating
    the checkbox widgets. This avoids the widget
    session-state error.
    """

    for appliance_key in APPLIANCE_NAMES:

        st.session_state[
            f"switch_{appliance_key}"
        ] = enabled


# Create the appliance controls in the sidebar.

with st.sidebar:

    st.header("🔌 Appliance Switches")

    st.caption(
        "These are simulation controls, "
        "not physical smart plugs."
    )

    appliance_enabled = {}

    for appliance_key, appliance_label in APPLIANCE_NAMES.items():

        switch_key = f"switch_{appliance_key}"

        current_status = st.session_state[switch_key]

        status_label = (
            "ON" if current_status else "OFF"
        )

        appliance_enabled[appliance_key] = st.checkbox(
            f"{appliance_label} — {status_label}",
            key=switch_key
        )

    st.divider()

    st.button(
        "Turn all appliances ON",
        use_container_width=True,
        on_click=set_all_appliances,
        args=(True,)
    )

    st.button(
        "Turn all appliances OFF",
        use_container_width=True,
        on_click=set_all_appliances,
        args=(False,)
    )


st.info(
    f"Manual scenario controls: {temperature}°C outdoors "
    f"with {occupants} occupant(s) at home. "
    "These sliders affect the separate scenario analysis below; "
    "the live simulation uses the generated daily occupancy and weather profiles."
)


# -----------------------------------------
# LIVE SIMULATION - FAST AND PRESENTATION MODES
# -----------------------------------------

st.divider()
st.header("Live Household Energy Simulation")

simulation_mode = st.selectbox(
    "Simulation Speed",
    ["Fast Mode (900×)", "Presentation Mode (17,280×)"],
    key="live_simulation_mode"
)

if simulation_mode == "Fast Mode (900×)":
    st.caption("Fast Mode: one 15-minute reading is generated every real second. A full day takes 96 seconds.")
    readings_per_update = 1
else:
    st.caption("Presentation Mode: 96 readings are generated in five batches over approximately five seconds.")
    readings_per_update = 20

# Initialise persistent live-simulation state.
if "live_running" not in st.session_state:
    st.session_state.live_running = False
if "live_timestamp" not in st.session_state:
    st.session_state.live_timestamp = datetime.combine(
        datetime.today().date(), datetime.min.time()
    )
if "live_records" not in st.session_state:
    st.session_state.live_records = []

# Start, pause and reset controls.
start_col, pause_col, stop_col = st.columns(3)
with start_col:
    st.button(
        "▶ Start / Resume", use_container_width=True,
        key="live_start_button",
        on_click=lambda: st.session_state.update(live_running=True)
    )
with pause_col:
    st.button(
        "⏸ Pause", use_container_width=True,
        key="live_pause_button",
        on_click=lambda: st.session_state.update(live_running=False)
    )
with stop_col:
    def stop_live_simulation():
        st.session_state.live_running = False
        st.session_state.live_records = []
        st.session_state.live_timestamp = datetime.combine(
            datetime.today().date(), datetime.min.time()
        )

    st.button(
        "⏹ Stop / Reset", use_container_width=True,
        key="live_stop_button", on_click=stop_live_simulation
    )

@st.fragment(run_every="1s")
def live_monitor():
    """Generate live readings at the selected presentation speed."""

    if st.session_state.live_running:
        remaining = 96 - len(st.session_state.live_records)
        batch_size = min(readings_per_update, remaining)

        for _ in range(batch_size):
            # Use the generated daily profiles so live occupancy
            # and outdoor temperature change throughout the virtual day.
            simulated_timestamp = st.session_state.live_timestamp
            live_occupants = LIVE_OCCUPANCY_BY_TIME.get(
                simulated_timestamp, 4
            )
            live_temperature = LIVE_WEATHER_BY_TIME.get(
                simulated_timestamp, 10.0
            )

            reading = generate_live_reading(
                appliances,
                simulated_timestamp,
                live_occupants,
                live_temperature
            )

            # Apply the dashboard's appliance ON/OFF switches.
            for appliance_name, is_enabled in appliance_enabled.items():
                if not is_enabled:
                    reading["appliance_energy_kwh"][appliance_name] = 0.0

            reading["total_energy_kwh"] = round(
                sum(reading["appliance_energy_kwh"].values()), 4
            )
            reading["total_power_kw"] = round(
                reading["total_energy_kwh"] / (15 / 60), 4
            )

            st.session_state.live_records.append(reading)
            st.session_state.live_timestamp += timedelta(minutes=15)

        # Stop automatically after one complete simulated day (96 readings).
        if len(st.session_state.live_records) >= 96:
            st.session_state.live_running = False

    if st.session_state.live_records:
        latest = st.session_state.live_records[-1]
        total_live_energy = sum(
            record["total_energy_kwh"]
            for record in st.session_state.live_records
        )

        metric_a, metric_b, metric_c, metric_d = st.columns(4)
        metric_a.metric(
            "Simulation Time (hrs)",
            latest["timestamp"].strftime("%H:%M")
        )
        metric_b.metric(
            "Latest Energy Reading",
            f'{latest["total_energy_kwh"]:.3f} kWh'
        )
        metric_c.metric(
            "Current Power Demand",
            f'{latest["total_power_kw"]:.3f} kW'
        )
        metric_d.metric("Total Energy Since Start", f"{total_live_energy:.3f} kWh")

        condition_a, condition_b = st.columns(2)
        condition_a.metric(
            "Current Occupancy",
            f'{latest["occupants_at_home"]} / 4 people'
        )
        condition_b.metric(
            "Outdoor Temperature",
            f'{latest["outdoor_temperature_c"]:.1f} °C'
        )

        # Intelligent analysis of the latest live reading.
        energy_analysis = analyse_energy(latest, appliances)

        st.subheader("Intelligent Energy Management")
        st.caption("Rule-based analysis of the latest simulated reading.")

        if energy_analysis["alerts"]:
            for alert in energy_analysis["alerts"]:
                st.warning(alert)
        else:
            st.success("No high-demand alert for the latest reading.")

        for recommendation in energy_analysis["recommendations"]:
            st.info(recommendation)

        live_dataframe = pd.DataFrame([
            {
                "Time": record["timestamp"],
                "Energy (kWh)": record["total_energy_kwh"]
            }
            for record in st.session_state.live_records
        ])

        st.subheader("Live Graph — Household Energy Consumption")
        st.caption("Electricity consumed during each simulated 15-minute interval.")
        live_fig, live_ax = plt.subplots(figsize=(11, 4))
        live_ax.plot(
            live_dataframe["Time"], live_dataframe["Energy (kWh)"],
            marker="o", linewidth=2
        )
        live_ax.set_title("Energy Consumption per 15-Minute Interval")
        live_ax.set_xlabel("Simulation Time (hours)")
        live_ax.set_ylabel("Energy Consumed (kWh)")
        live_ax.grid(True, alpha=0.3)
        live_fig.autofmt_xdate()
        live_fig.tight_layout()
        st.pyplot(live_fig, use_container_width=True)
        plt.close(live_fig)

        live_appliance_dataframe = pd.DataFrame([
            {
                "timestamp": record["timestamp"],
                **record["appliance_energy_kwh"],
                "total_energy_kwh": record["total_energy_kwh"]
            }
            for record in st.session_state.live_records
        ])

        st.subheader("Chart 1 — Cumulative Household Energy Consumption")
        st.caption("Total electricity accumulated from the beginning of this simulated day.")
        cumulative_dataframe = live_dataframe.copy()
        cumulative_dataframe["Cumulative Energy (kWh)"] = cumulative_dataframe["Energy (kWh)"].cumsum()
        cumulative_fig, cumulative_ax = plt.subplots(figsize=(11, 4))
        cumulative_ax.plot(
            cumulative_dataframe["Time"],
            cumulative_dataframe["Cumulative Energy (kWh)"], linewidth=2
        )
        cumulative_ax.set_title("Total Energy Accumulated Since Start")
        cumulative_ax.set_xlabel("Simulation Time (hours)")
        cumulative_ax.set_ylabel("Cumulative Energy (kWh)")
        cumulative_ax.grid(True, alpha=0.3)
        cumulative_fig.autofmt_xdate()
        cumulative_fig.tight_layout()
        st.pyplot(cumulative_fig, use_container_width=True)
        plt.close(cumulative_fig)

        st.subheader("Chart 2 — Appliance Energy Consumption Breakdown")
        st.caption("Each appliance's share of total electricity consumed so far.")
        live_appliance_totals = live_appliance_dataframe[APPLIANCE_COLUMNS].sum()
        positive_live_totals = live_appliance_totals[live_appliance_totals > 0]

        if not positive_live_totals.empty and total_live_energy > 0:
            donut_fig, donut_ax = plt.subplots(figsize=(9, 6))
            wedges, _ = donut_ax.pie(
                positive_live_totals.values, startangle=90,
                wedgeprops={"width": 0.42}
            )
            donut_ax.text(
                0, 0, f"{total_live_energy:.2f}\nkWh",
                ha="center", va="center", fontsize=18, fontweight="bold"
            )
            legend_labels = [
                f"{APPLIANCE_NAMES[name]}: {value / total_live_energy * 100:.1f}%"
                for name, value in positive_live_totals.items()
            ]
            donut_ax.legend(
                wedges, legend_labels, loc="center left",
                bbox_to_anchor=(1, 0.5), frameon=False
            )
            donut_ax.set_title("Share of Cumulative Energy Consumption by Appliance")
            donut_ax.set_ylabel("Energy share (%)")
            donut_ax.set_aspect("equal")
            donut_fig.tight_layout()
            st.pyplot(donut_fig, use_container_width=True)
            plt.close(donut_fig)
        else:
            st.info("No appliance consumption to display yet.")

        st.progress(len(st.session_state.live_records) / 96)
        st.caption(
            f"Simulated day progress: {len(st.session_state.live_records)} / 96 readings"
        )
        if len(st.session_state.live_records) == 96:
            st.success("Complete simulated day: 24 hours of readings generated.")
    else:
        st.info("Select a simulation speed and press Start to begin.")

live_monitor()


# -----------------------------------------
# 9. RUN SIMULATION AND APPLY SWITCHES
# -----------------------------------------

simulation_data = simulate_day(
    data["timestamp"],
    temperature,
    occupants
)

# Apply the appliance ON/OFF settings.

for appliance_key, is_enabled in appliance_enabled.items():

    if not is_enabled:

        simulation_data[appliance_key] = 0.0


# Recalculate total energy after applying switches.

simulation_data["total_energy_kwh"] = (
    simulation_data[APPLIANCE_COLUMNS].sum(axis=1)
)


# Calculate energy indicators.

daily_energy = float(
    simulation_data["total_energy_kwh"].sum()
)

average_energy = float(
    simulation_data["total_energy_kwh"].mean()
)

peak_energy = float(
    simulation_data["total_energy_kwh"].max()
)

appliance_totals = simulation_data[
    APPLIANCE_COLUMNS
].sum()

radiator_energy = float(
    appliance_totals["electric_radiator"]
)

radiator_share = (
    100 * radiator_energy / daily_energy
    if daily_energy else 0
)


# -----------------------------------------
# 10. ENERGY SUMMARY INDICATORS
# -----------------------------------------

st.divider()

st.header("Energy Consumption Overview")

a, b, c = st.columns(3)

a.metric(
    "Simulated Daily Consumption",
    f"{daily_energy:.2f} kWh"
)

b.metric(
    "Average per 15 Minutes",
    f"{average_energy:.3f} kWh"
)

c.metric(
    "Peak per 15 Minutes",
    f"{peak_energy:.3f} kWh"
)


# -----------------------------------------
# 11-12. LIVE CHARTS
# -----------------------------------------
# The three live charts are rendered inside live_monitor() above,
# so they refresh together with each new simulated reading.


# -----------------------------------------
# 13. PEAK-HOUR OBSERVATION
# -----------------------------------------

# Calculate the highest-consumption hour without adding another chart.

hourly = simulation_data.copy()

hourly["hour"] = hourly["timestamp"].dt.hour

hourly_totals = hourly.groupby("hour")[
    "total_energy_kwh"
].sum()

hourly_totals = hourly_totals.reindex(
    range(24),
    fill_value=0
)

hourly_totals.index = [
    f"{hour:02d}:00"
    for hour in hourly_totals.index
]

peak_hour = hourly_totals.idxmax()

st.write(
    f"Highest simulated hourly consumption occurs at "
    f"**{peak_hour}** ({hourly_totals.max():.2f} kWh)."
)


# -----------------------------------------
# 16. DETAILED SIMULATION DATA
# -----------------------------------------

st.divider()

st.subheader(
    "Simulated Household Energy Records"
)

st.dataframe(
    simulation_data,
    use_container_width=True
)


# -----------------------------------------
# 17. ENERGY OBSERVATIONS
# -----------------------------------------

st.subheader("Energy Observation")

st.write(
    f"Electric radiators account for "
    f"{radiator_share:.1f}% "
    "of simulated daily consumption."
)

if not appliance_enabled["electric_radiator"]:

    st.info(
        "Electric radiators are switched OFF "
        "in this scenario."
    )

elif temperature < 10:

    st.warning(
        "Cold outdoor conditions increase "
        "simulated heating demand."
    )

else:

    st.success(
        "Outdoor temperature is relatively mild "
        "under these simulation settings."
    )

if occupants == 0:

    st.info(
        "The household is set to unoccupied; "
        "some appliance activities are reduced "
        "or switched off by the model."
    )

if not appliance_enabled["refrigerator"]:

    st.warning(
        "The refrigerator is switched OFF in this "
        "hypothetical scenario. This is not a "
        "real-world recommendation for food safety."
    )


# -----------------------------------------
# 18. SPOKEN ENERGY REPORT
# -----------------------------------------

st.divider()

st.header(
    "🎙️ Paris Smart Energy Voice Assistant"
)

st.write(
    "Press the button to hear your current "
    "household energy report."
)

voice_message = (
    "Welcome to your Paris Smart Home Energy Dashboard. "
    f"Outdoor temperature: {temperature} degrees Celsius. "
    f"Occupants at home: {occupants}. "
    f"Simulated daily electricity use: "
    f"{daily_energy:.2f} kilowatt hours. "
    f"Average per fifteen minutes: "
    f"{average_energy:.3f} kilowatt hours. "
    f"Peak fifteen-minute consumption: "
    f"{peak_energy:.3f} kilowatt hours. "
    f"Electric radiators use {radiator_energy:.2f} "
    f"kilowatt hours, or {radiator_share:.1f} "
    "percent of the total. "
    f"The highest-consumption hour begins at {peak_hour}. "
    "All results are from a simulation, not a smart meter."
)

speak_text(
    voice_message,
    "daily_report"
)


# -----------------------------------------
# 19. TYPED AND SPOKEN ENERGY ASSISTANT
# -----------------------------------------

st.divider()

st.header("💡 Ask Your Energy Assistant")

st.write(
    "Ask by microphone or type a question. "
    "This assistant uses rule-based answers "
    "from the current simulation."
)

# Microphone input

st.subheader(
    "🎙️ Ask a Question by Voice"
)

st.write(
    "Click Start recording, speak, "
    "and click Stop recording."
)

voice_question = speech_to_text(
    language="en",
    start_prompt="🎙️ Start recording",
    stop_prompt="⏹️ Stop recording",
    just_once=True,
    use_container_width=True,
    key="energy_voice_input"
)

if voice_question:

    st.success(
        f"Your spoken question: {voice_question}"
    )


# Typed question input

st.subheader(
    "⌨️ Or Type Your Question"
)

typed_question = st.text_input(
    "Your question",
    placeholder="Which appliance uses the most electricity?",
    key="energy_typed_question"
)

ask_button = st.button(
    "Get Energy Advice",
    type="primary"
)


# Process question

if voice_question or ask_button:

    selected_question = (
        voice_question
        if voice_question
        else typed_question
    )

    if not selected_question.strip():

        st.warning(
            "Please speak or type a question first."
        )

    else:

        answer = generate_energy_answer(
            selected_question,
            simulation_data,
            temperature,
            occupants
        )

        st.session_state[
            "energy_assistant_answer"
        ] = answer

        st.session_state[
            "energy_assistant_question"
        ] = selected_question

        st.session_state[
            "energy_assistant_scenario"
        ] = (
            temperature,
            occupants,
            tuple(appliance_enabled.items()),
        )


# Display and speak answer

if "energy_assistant_answer" in st.session_state:

    current_scenario = (
        temperature,
        occupants,
        tuple(appliance_enabled.items()),
    )

    previous_scenario = st.session_state.get(
        "energy_assistant_scenario"
    )

    if previous_scenario != current_scenario:

        st.info(
            "The controls changed. Ask your question "
            "again for an updated answer."
        )

    else:

        st.subheader(
            "Assistant's Answer"
        )

        st.write(
            st.session_state[
                "energy_assistant_answer"
            ]
        )

        speak_text(
            st.session_state[
                "energy_assistant_answer"
            ],
            "assistant_answer"
        )


# -----------------------------------------
# 20. PROJECT NOTES
# -----------------------------------------

st.divider()

st.caption(
    "Educational simulation with assumed appliance "
    "operating rules; not actual smart-meter measurements."
)

st.caption(
    "Microphone transcription uses streamlit-mic-recorder. "
    "Spoken output uses browser text-to-speech."
)

st.caption(
    "The appliance ON/OFF switches change simulated "
    "calculations only; they do not operate physical appliances."
)

