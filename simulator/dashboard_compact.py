import sys
from pathlib import Path
from datetime import date, datetime, timedelta

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from simulator.household import appliances, household as household_config
from simulator.supabase_client import get_supabase_client
from simulator.energy_engine import generate_live_reading, get_operating_fraction
from simulator.energy_manager import manage_energy
from simulator.occupancy import generate_daily_occupancy
from simulator.weather import generate_daily_weather

st.set_page_config(page_title="Paris Smart Home Energy", page_icon="🏠", layout="wide")

st.markdown("""
<style>
.block-container {padding-top:1.5rem;padding-bottom:.5rem;max-width:1500px}
h1 {margin-top:.25rem !important; line-height:1.25 !important;}
[data-testid="stMetric"] {background:#18243a;padding:10px 13px;border-radius:10px;border:1px solid #293a55}
[data-testid="stMetricLabel"] {color:#c8d4e5}
[data-testid="stMetricValue"] {color:#fff}
div[data-testid="stTabs"] button {font-weight:600}
footer {visibility:hidden}
</style>
""", unsafe_allow_html=True)

APPLIANCE_LABELS = {a["name"]: a["name"].replace("_", " ").title() for a in appliances}
APPLIANCE_KEYS = list(APPLIANCE_LABELS)
DEFAULT_TARIFF = 0.25  # Illustrative tariff; user can change it in Settings.

def make_environment(selected_date):
    occ = generate_daily_occupancy(selected_date)
    weather = generate_daily_weather(selected_date)
    return (
        {r["timestamp"]: r["occupants_at_home"] for r in occ},
        {r["timestamp"]: r["outdoor_temperature_c"] for r in weather},
    )

def save_completed_simulation():
    """Save one completed 24-hour run and its household to Supabase."""
    supabase = get_supabase_client()

    household_payload = {
        "household_code": household_config["household_id"],
        "location": household_config["location"],
        "household_type": household_config["household_type"],
        "number_of_occupants": household_config["number_of_occupants"],
        "number_of_bedrooms": household_config["number_of_bedrooms"],
        "number_of_rooms": household_config["number_of_rooms"],
        "heating_system": household_config["heating_system"],
        "has_air_conditioner": household_config["has_air_conditioner"],
        "simulation_interval_minutes": household_config["simulation_interval_minutes"],
    }

    household_result = (
        supabase.table("households")
        .upsert(household_payload, on_conflict="household_code")
        .select("id")
        .execute()
    )
    if not household_result.data:
        raise RuntimeError("Supabase did not return the household record.")
    household_id = household_result.data[0]["id"]

    conventional_kwh = sum(
        row["total_energy_kwh"] for row in st.session_state.conventional_records
    )
    smart_kwh = sum(
        row["total_energy_kwh"] for row in st.session_state.smart_records
    )
    tariff = float(st.session_state.electricity_tariff)
    conventional_cost = conventional_kwh * tariff
    smart_cost = smart_kwh * tariff

    simulation_payload = {
        "household_id": household_id,
        "simulation_date": st.session_state.live_date.isoformat(),
        "interval_minutes": int(household_config["simulation_interval_minutes"]),
        "electricity_tariff_eur_kwh": tariff,
        "conventional_energy_kwh": conventional_kwh,
        "smart_energy_kwh": smart_kwh,
        "conventional_cost_eur": conventional_cost,
        "smart_cost_eur": smart_cost,
        "energy_saved_kwh": conventional_kwh - smart_kwh,
        "cost_saved_eur": conventional_cost - smart_cost,
        "status": "completed",
    }
    supabase.table("simulation_runs").insert(simulation_payload).execute()

def initialise_state():
    today = date.today()
    defaults = {
        "live_running": False,
        "conventional_records": [],
        "smart_records": [],
        "management_actions": [],
        "management_recommendations": [],
        "live_timestamp": datetime.combine(today, datetime.min.time()),
        "live_date": today,
        "electricity_tariff": DEFAULT_TARIFF,
        "indoor_temperature_c": 18.0,
        "radiator_heating_on": True,
        "smart_indoor_temperature_c": 18.0,
        "smart_radiator_heating_on": True,
        "simulation_save_attempted": False,
        "simulation_save_message": "",
        "simulation_save_ok": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    if "live_occupancy" not in st.session_state or "live_weather" not in st.session_state:
        st.session_state.live_occupancy, st.session_state.live_weather = make_environment(today)
    for name in APPLIANCE_KEYS:
        st.session_state.setdefault(f"enabled_{name}", True)

def reset_simulation():
    today = date.today()
    st.session_state.live_running = False
    st.session_state.conventional_records = []
    st.session_state.smart_records = []
    st.session_state.management_actions = []
    st.session_state.management_recommendations = []
    st.session_state.live_date = today
    st.session_state.live_timestamp = datetime.combine(today, datetime.min.time())
    st.session_state.indoor_temperature_c = 18.0
    st.session_state.radiator_heating_on = True
    st.session_state.smart_indoor_temperature_c = 18.0
    st.session_state.smart_radiator_heating_on = True
    st.session_state.simulation_save_attempted = False
    st.session_state.simulation_save_message = ""
    st.session_state.simulation_save_ok = False
    st.session_state.live_occupancy, st.session_state.live_weather = make_environment(today)

initialise_state()

st.title("🏠 Paris Smart Home Energy")
st.caption("LIVE HOUSEHOLD MONITORING · SIMULATED DATA")
st.markdown("Monitor household electricity use and evaluate the impact of intelligent energy management.")

performance_tab, overview_tab, appliances_tab, assistant_tab = st.tabs([
    "Performance Evaluation", "Overview", "Appliance Analysis", "Assistant & Settings"
])

with overview_tab:
    mode_col, start_col, pause_col, reset_col = st.columns([2, 1, 1, 1])
    with mode_col:
        speed = st.selectbox(
            "Simulation speed",
            ["Fast (15 minutes per second)", "Presentation (4 hours per second)"],
            key="compact_speed",
        )
    batch_size = 1 if speed.startswith("Fast") else 16
    with start_col:
        st.button("▶ Start / Resume", use_container_width=True,
                  on_click=lambda: st.session_state.update(live_running=True))
    with pause_col:
        st.button("⏸ Pause", use_container_width=True,
                  on_click=lambda: st.session_state.update(live_running=False))
    with reset_col:
        st.button("↺ Reset", use_container_width=True, on_click=reset_simulation)

    @st.fragment(run_every="1s")
    def live_panel():
        if st.session_state.live_running:
            remaining = 96 - len(st.session_state.conventional_records)
            for _ in range(min(batch_size, remaining)):
                timestamp = st.session_state.live_timestamp
                occupants = st.session_state.live_occupancy.get(timestamp, 4)
                temperature = st.session_state.live_weather.get(timestamp, 10.0)

                indoor_temp = st.session_state.indoor_temperature_c
                radiator_on = st.session_state.radiator_heating_on

                # Thermostat hysteresis: switch on below 19°C, switch off at 21°C.
                if indoor_temp < 19.0:
                    radiator_on = True
                elif indoor_temp >= 21.0:
                    radiator_on = False

                radiator_enabled = st.session_state.get("enabled_electric_radiator", True)
                if not radiator_enabled:
                    radiator_on = False

                conventional = generate_live_reading(
                    appliances, timestamp, occupants, temperature,
                    indoor_temperature=indoor_temp,
                    radiator_heating_on=radiator_on,
                )
                for name in APPLIANCE_KEYS:
                    if not st.session_state.get(f"enabled_{name}", True):
                        conventional["appliance_energy_kwh"][name] = 0.0
                conventional["total_energy_kwh"] = round(sum(conventional["appliance_energy_kwh"].values()), 4)
                conventional["total_power_kw"] = round(conventional["total_energy_kwh"] / 0.25, 4)

                # Simple illustrative building model: outdoor heat loss plus radiator heat gain.
                radiator = next((a for a in appliances if a["name"] == "electric_radiator"), None)
                radiator_fraction = 0.15 if radiator_on and radiator_enabled else 0.0
                radiator_kw = (
                    radiator["power_w"] * radiator.get("quantity", 1) / 1000
                    if radiator else 0.0
                )
                heat_gain_c = 0.12 * radiator_fraction * (radiator_kw / 1.5)
                heat_loss_c = max(0.0, indoor_temp - temperature) * 0.003
                next_indoor_temp = max(
                    temperature, indoor_temp + heat_gain_c - heat_loss_c
                )
                st.session_state.indoor_temperature_c = round(next_indoor_temp, 2)
                st.session_state.radiator_heating_on = radiator_on

                conventional["indoor_temperature_c"] = indoor_temp
                conventional["radiator_heating_on"] = radiator_on

                smart_result = manage_energy(
                    conventional,
                    appliances,
                    smart_indoor_temperature=st.session_state.smart_indoor_temperature_c,
                    smart_radiator_heating_on=st.session_state.smart_radiator_heating_on,
                    radiator_enabled=st.session_state.get("enabled_electric_radiator", True),
                )

                # Update the smart home's indoor temperature independently.
                smart_reading = smart_result["reading"]
                smart_radiator = next(
                    (a for a in appliances if a["name"] == "electric_radiator"), None
                )
                smart_radiator_kw = (
                    smart_radiator["power_w"] * smart_radiator.get("quantity", 1) / 1000
                    if smart_radiator else 0.0
                )
                smart_heat_gain = (
                    0.12 * (0.15 if smart_result["smart_radiator_heating_on"] else 0.0)
                    * (smart_radiator_kw / 1.5)
                )
                smart_heat_loss = max(
                    0.0, st.session_state.smart_indoor_temperature_c - temperature
                ) * 0.003
                next_smart_temp = max(
                    temperature,
                    st.session_state.smart_indoor_temperature_c
                    + smart_heat_gain - smart_heat_loss,
                )
                st.session_state.smart_indoor_temperature_c = round(next_smart_temp, 2)
                st.session_state.smart_radiator_heating_on = smart_result[
                    "smart_radiator_heating_on"
                ]
                smart_reading["indoor_temperature_c"] = round(next_smart_temp, 2)

                st.session_state.conventional_records.append(conventional)
                st.session_state.smart_records.append(smart_reading)
                for action in smart_result["actions"]:
                    if action not in st.session_state.management_actions:
                        st.session_state.management_actions.append(action)
                for recommendation in smart_result["recommendations"]:
                    if recommendation not in st.session_state.management_recommendations:
                        st.session_state.management_recommendations.append(recommendation)
                st.session_state.live_timestamp += timedelta(minutes=15)

            if len(st.session_state.conventional_records) >= 96:
                st.session_state.live_running = False

        # Save once only, after all 96 intervals have completed.
        if (
            len(st.session_state.conventional_records) == 96
            and not st.session_state.simulation_save_attempted
        ):
            st.session_state.simulation_save_attempted = True
            try:
                save_completed_simulation()
                st.session_state.simulation_save_ok = True
                st.session_state.simulation_save_message = "Simulation data saved"
            except Exception as error:
                st.session_state.simulation_save_ok = False
                st.session_state.simulation_save_message = "Simulation data could not be saved. Please try again."

        if st.session_state.simulation_save_message:
            if st.session_state.simulation_save_ok:
                st.toast("Simulation data saved", icon="✅", duration=4)
            else:
                st.toast("Simulation data could not be saved. Please try again.", icon="⚠️", duration=4)
            st.session_state.simulation_save_message = None

        baseline = st.session_state.conventional_records
        smart = st.session_state.smart_records
        if not baseline:
            st.info("Press Start to begin the 24-hour household simulation.")
            return

        latest = smart[-1]
        smart_total = sum(r["total_energy_kwh"] for r in smart)
        baseline_total = sum(r["total_energy_kwh"] for r in baseline)
        date_label = st.session_state.live_date.strftime("%A, %d %B %Y")

        st.caption(f"Simulation date: {date_label} · {len(smart)} of 96 intervals")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Smart energy used", f"{smart_total:.2f} kWh")
        m2.metric("Energy saved (24h)", f"{max(0, baseline_total-smart_total):.2f} kWh")
        average_occupants = sum(r["occupants_at_home"] for r in smart) / len(smart)
        average_outdoor = sum(r["outdoor_temperature_c"] for r in smart) / len(smart)
        m3.metric("Average occupancy", f"{round(average_occupants)} / 4")
        m4.metric("Average outdoor temperature", f"{average_outdoor:.1f} °C")
        st.caption(
            f'Conventional indoor temperature: {st.session_state.indoor_temperature_c:.1f} °C '
            f'· Smart indoor temperature: {st.session_state.smart_indoor_temperature_c:.1f} °C'
        )
        progress_fraction = len(smart) / 96
        progress_time = latest["timestamp"] + timedelta(minutes=15)
        progress_label = "24:00 (completed)" if len(smart) == 96 else progress_time.strftime("%H:%M")
        st.progress(
            progress_fraction,
            text=f"24-hour simulation progress · {progress_label} / 24:00"
        )
        st.caption("The dashboard summarizes the complete 24-hour results when all 96 intervals are complete.")

        left, right = st.columns([1.55, 1])
        with left:
            st.subheader("Energy consumption trend")
            times = [r["timestamp"].strftime("%H:%M") for r in smart]
            fig, ax = plt.subplots(figsize=(7, 2.45))
            ax.plot(
                times,
                [r["total_energy_kwh"] for r in baseline],
                label="Conventional",
                color="orange",
                linewidth=1.5,
            )
            ax.plot(
                times,
                [r["total_energy_kwh"] for r in smart],
                label="Smart management",
                color="green",
                linewidth=1.7,
            )
            tick_step = max(1, len(times) // 8)
            tick_positions = list(range(0, len(times), tick_step))
            ax.set_xticks(tick_positions)
            ax.set_xticklabels([times[i] for i in tick_positions], rotation=0)
            ax.set_xlabel("Time of day")
            ax.set_ylabel("Energy consumption (kWh per 15 min)")
            ax.grid(alpha=.22)
            ax.legend(fontsize=8, loc="upper right")
            fig.tight_layout()
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)

        with right:
            st.subheader("24-hour energy-management report")
            if len(smart) < 96:
                st.info(
                    "The complete management report will appear after the "
                    "24-hour simulation finishes."
                )
            else:
                daily_saved = max(
                    0.0,
                    sum(r["total_energy_kwh"] for r in baseline)
                    - sum(r["total_energy_kwh"] for r in smart),
                )
                st.write(f"**Energy saved over 24 hours:** {daily_saved:.2f} kWh")

                # Summarize repeated interval-level events into a short daily report.
                daily_actions = st.session_state.management_actions
                summaries = []
                if any("thermostat" in item.lower() for item in daily_actions):
                    summaries.append(
                        "Heating was adjusted using the occupancy-based thermostat."
                    )
                if any("paused " in item.lower() for item in daily_actions):
                    summaries.append(
                        "Non-essential appliances were paused while the home was empty."
                    )
                if any("temporarily reduced flexible loads" in item.lower()
                       for item in daily_actions):
                    summaries.append(
                        "Flexible appliance demand was reduced during high-demand periods."
                    )

                st.write("**Daily actions**")
                if summaries:
                    for summary in summaries:
                        st.success(summary)
                else:
                    st.success("No automatic control actions were needed.")

                if st.session_state.management_recommendations:
                    st.write("**Daily recommendation**")
                    st.caption(
                        "Schedule flexible appliance usage at different times, where possible, "
                        "to reduce peak electricity demand."
                    )

        with st.expander("Occupancy schedule", expanded=False):
            profile = st.session_state.live_occupancy
            ordered = sorted(profile)
            rows, start_time = [], ordered[0] if ordered else None
            if start_time:
                previous = profile[start_time]
                for current in ordered[1:]:
                    if profile[current] != previous:
                        rows.append({"From": start_time.strftime("%H:%M"), "People home": f"{previous} / 4"})
                        start_time, previous = current, profile[current]
                rows.append({"From": start_time.strftime("%H:%M"), "People home": f"{previous} / 4"})
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            st.caption("Generated occupancy profile; not live sensor data.")

    live_panel()

with performance_tab:
    st.subheader("Conventional vs. intelligent operation")
    st.caption("Both scenarios use the same occupancy, weather, appliances, and 15-minute intervals. Smart heating uses a 19.5°C occupied target and a 16.5°C unoccupied setback.")
    baseline = st.session_state.conventional_records
    smart = st.session_state.smart_records
    if not baseline:
        st.info("Start the simulation to build the performance comparison.")
    else:
        conventional_kwh = sum(r["total_energy_kwh"] for r in baseline)
        smart_kwh = sum(r["total_energy_kwh"] for r in smart)
        saved_kwh = max(0.0, conventional_kwh - smart_kwh)
        saving_pct = (saved_kwh / conventional_kwh * 100) if conventional_kwh else 0.0
        tariff = st.session_state.electricity_tariff
        conventional_cost = conventional_kwh * tariff
        smart_cost = smart_kwh * tariff
        conventional_peak = max(r["total_power_kw"] for r in baseline)
        smart_peak = max(r["total_power_kw"] for r in smart)
        peak_reduction = max(0.0, conventional_peak - smart_peak)
        a, b, c = st.columns(3)
        a.metric("Energy saved (24h)", f"{saved_kwh:.3f} kWh", f"{saving_pct:.1f}%")
        b.metric("Estimated cost saved (24h)", f"€{max(0, conventional_cost-smart_cost):.2f}")
        c.metric("Peak-demand reduction", f"{peak_reduction:.3f} kW")
        comparison = pd.DataFrame({
            "Measure": ["Energy use", "Estimated electricity cost", "Peak demand"],
            "Conventional": [f"{conventional_kwh:.3f} kWh", f"€{conventional_cost:.2f}", f"{conventional_peak:.3f} kW"],
            "Smart management": [f"{smart_kwh:.3f} kWh", f"€{smart_cost:.2f}", f"{smart_peak:.3f} kW"],
        })
        st.dataframe(comparison, use_container_width=True, hide_index=True)
        st.caption(f"Cost estimate uses an adjustable illustrative rate of €{tariff:.2f}/kWh. It is not an EDF tariff quotation.")
        if saved_kwh == 0:
            st.warning("No energy savings have been recorded yet. The controller only reduces eligible non-essential loads when its rules are triggered.")
        st.caption("Peak demand is the maximum average power over a 15-minute interval.")

with appliances_tab:
    st.subheader("Appliance consumption")
    baseline = st.session_state.conventional_records
    smart = st.session_state.smart_records
    if not baseline:
        st.info("Start the simulation to see appliance-level consumption.")
    else:
        totals = {name: 0.0 for name in APPLIANCE_KEYS}
        for record in smart:
            for name, value in record["appliance_energy_kwh"].items():
                totals[name] = totals.get(name, 0.0) + value

        accumulated_df = pd.DataFrame(
            [{"Appliance": APPLIANCE_LABELS[k], "24-hour energy (kWh)": v}
             for k, v in totals.items() if v > 0]
        ).sort_values("24-hour energy (kWh)", ascending=False)

        st.subheader("Total appliance consumption — 24 hours")
        if len(smart) < 96:
            st.info("The full-day appliance chart will be available when all 96 intervals are complete.")
        elif accumulated_df.empty:
            st.info("No appliance consumption was recorded.")
        else:
            st.bar_chart(accumulated_df.set_index("Appliance"), horizontal=True)
            st.caption("Each bar shows the total electricity consumed by that appliance over the complete 24-hour simulation.")

    with st.expander("Appliance ON/OFF settings"):
        st.caption("ON enables an appliance; it does not force continuous operation. The television is scheduled for 6–10 PM. The hot plate is modelled in 30-minute hot-plate meal-preparation windows and a 15-minute oven period, and the electric oven for 15 minutes. Other appliances follow their programmed schedules and household conditions. These controls affect the simulation only.")
        cols = st.columns(3)
        for i, name in enumerate(APPLIANCE_KEYS):
            with cols[i % 3]:
                st.checkbox(APPLIANCE_LABELS[name], key=f"enabled_{name}")

with assistant_tab:
    st.subheader("Energy assistant")
    if len(st.session_state.smart_records) == 96:
        day_kwh = sum(r["total_energy_kwh"] for r in st.session_state.smart_records)
        st.metric("Total managed consumption (24h)", f"{day_kwh:.2f} kWh")
        baseline_day = sum(r["total_energy_kwh"] for r in st.session_state.conventional_records)
        st.metric("Energy saved against conventional use", f"{max(0.0, baseline_day-day_kwh):.2f} kWh")
        st.subheader("Daily management summary")
        action_text = st.session_state.management_actions
        if any("thermostat" in item.lower() for item in action_text):
            st.success("Heating was adjusted using the occupancy-based thermostat.")
        if any("paused " in item.lower() for item in action_text):
            st.success("Non-essential appliances were paused while the home was empty.")
        if any("temporarily reduced flexible loads" in item.lower()
               for item in action_text):
            st.success("Flexible appliance demand was reduced during high-demand periods.")
        if not action_text:
            st.success("No automatic control actions were needed.")
        st.subheader("Daily recommendation")
        st.info(
            "Schedule flexible appliance usage at different times, where possible, "
            "to reduce peak electricity demand."
        )
    elif st.session_state.smart_records:
        st.info("The full 24-hour energy-management report will appear when the simulation is complete.")
    else:
        st.info("Start the simulation to generate the 24-hour energy-management report.")
    st.divider()
    st.subheader("Simulation settings")
    st.number_input("Illustrative electricity price (€/kWh)", min_value=0.01, max_value=2.0,
                    step=0.01, key="electricity_tariff")
    st.caption("Synthetic household data and rule-based control. This prototype does not connect to real smart meters or operate physical appliances.")
