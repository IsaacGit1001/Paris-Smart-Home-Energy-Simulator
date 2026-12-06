
import json
import re
import sys
from pathlib import Path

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

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT))

from simulator.household import appliances
from simulator.energy_engine import calculate_interval_energy

APPLIANCE_NAMES = {
    "refrigerator": "Refrigerator",
    "television": "Television",
    "led_lighting": "LED Lighting",
    "electric_radiator": "Electric Radiators",
    "washing_machine": "Washing Machine",
    "electric_kettle": "Electric Kettle",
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
    f"Current scenario: {temperature}°C outdoors "
    f"with {occupants} occupant(s) at home."
)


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
# 11. CHART 1: DAILY CONSUMPTION LINE GRAPH
# -----------------------------------------

st.divider()

st.subheader(
    "Chart 1 — Daily Electricity Consumption"
)

st.line_chart(
    simulation_data.set_index("timestamp")[
        "total_energy_kwh"
    ]
)


# -----------------------------------------
# 12. CHART 2: APPLIANCE BAR CHART
# -----------------------------------------

st.subheader(
    "Chart 2 — Energy Consumption by Appliance"
)

named_totals = appliance_totals.rename(
    index=APPLIANCE_NAMES
)

st.bar_chart(named_totals)


# -----------------------------------------
# 13. CHART 3: APPLIANCE ENERGY SHARE DONUT
# -----------------------------------------

st.divider()

st.subheader(
    "Chart 3 — Appliance Energy Share"
)

st.write(
    "Each segment shows an appliance's percentage "
    "of total simulated electricity use."
)

positive = named_totals[
    named_totals > 0
]

if not positive.empty:

    fig, ax = plt.subplots(
        figsize=(7, 5)
    )

    wedges, _ = ax.pie(
        positive.values,
        startangle=90,
        wedgeprops={"width": 0.42}
    )

    ax.text(
        0,
        0,
        f"{daily_energy:.2f}\nkWh",
        ha="center",
        va="center",
        fontsize=15
    )

    legend_labels = [
        f"{name}: {value / positive.sum() * 100:.1f}%"
        for name, value in positive.items()
    ]

    ax.legend(
        wedges,
        legend_labels,
        loc="center left",
        bbox_to_anchor=(1, 0.5),
        frameon=False
    )

    ax.set_aspect("equal")

    fig.tight_layout()

    st.pyplot(fig)

    plt.close(fig)

else:

    st.info(
        "All appliances are switched off. "
        "There is no consumption to display."
    )


# -----------------------------------------
# 14. CHART 4: HOURLY ENERGY CONSUMPTION
# -----------------------------------------

st.divider()

st.subheader(
    "Chart 4 — Hourly Electricity Consumption"
)

hourly = simulation_data.copy()

hourly["hour"] = hourly[
    "timestamp"
].dt.hour

hourly_totals = hourly.groupby(
    "hour"
)["total_energy_kwh"].sum()

hourly_totals = hourly_totals.reindex(
    range(24),
    fill_value=0
)

hourly_totals.index = [
    f"{hour:02d}:00"
    for hour in hourly_totals.index
]

st.bar_chart(hourly_totals)

peak_hour = hourly_totals.idxmax()

st.write(
    f"Highest simulated hourly consumption "
    f"occurs at **{peak_hour}** "
    f"({hourly_totals.max():.2f} kWh)."
)


# -----------------------------------------
# 15. CHART 5: SCENARIO COMPARISON
# -----------------------------------------

st.divider()

st.subheader(
    "Chart 5 — Baseline vs. Hypothetical "
    "Energy-Saving Scenario"
)

st.write(
    "Compare the current appliance settings with "
    "a hypothetical 10% reduction in electric radiator energy use."
)

saving_data = simulation_data.copy()

# Hypothetical reduction in radiator consumption.

saving_data["electric_radiator"] = (
    saving_data["electric_radiator"] * 0.90
)

baseline_total = float(
    simulation_data[
        APPLIANCE_COLUMNS
    ].sum().sum()
)

saving_total = float(
    saving_data[
        APPLIANCE_COLUMNS
    ].sum().sum()
)

comparison = pd.DataFrame({

    "Daily energy (kWh)": [
        baseline_total,
        saving_total
    ]

}, index=[
    "Current settings",
    "10% less radiator energy"
])

st.bar_chart(comparison)

saved_kwh = (
    baseline_total - saving_total
)

saved_pct = (
    100 * saved_kwh / baseline_total
    if baseline_total else 0
)

st.metric(
    "Hypothetical daily energy reduction",
    f"{saved_kwh:.2f} kWh",
    f"{saved_pct:.1f}% of baseline"
)

st.caption(
    "Illustrative what-if calculation only. "
    "It does not predict actual savings or indoor comfort."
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

