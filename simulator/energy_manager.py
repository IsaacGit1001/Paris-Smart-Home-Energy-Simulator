# PARIS SMART HOME ENERGY SIMULATOR
# STAGE 7: INTELLIGENT ENERGY MANAGEMENT

from copy import deepcopy

SIMULATION_INTERVAL_HOURS = 0.25
PEAK_DEMAND_THRESHOLD_KW = 2.0

FLEXIBLE_APPLIANCES = {
    "television", "led_lighting", "washing_machine", "electric_kettle",
    "dishwasher", "microwave", "electric_oven", "oven",
    "hot_plate_cooker", "hot_plate", "iron", "laptop", "hair_dryer",
}

def manage_energy(reading, appliances, smart_indoor_temperature=None,
                 smart_radiator_heating_on=None, radiator_enabled=True):
    """
    Apply simulated smart controls to a copy of the conventional reading.
    Heating uses a 19.5°C occupied target and a 16.5°C unoccupied setback.
    Essential appliances are otherwise protected from curtailment.
    """
    managed = deepcopy(reading)
    energy = managed["appliance_energy_kwh"]
    appliance_info = {item["name"]: item for item in appliances}
    actions, recommendations = [], []
    occupants = managed.get("occupants_at_home", 0)

    smart_temp = (smart_indoor_temperature if smart_indoor_temperature is not None
                  else managed.get("indoor_temperature_c", 18.0))
    target = 19.5 if occupants > 0 else 16.5

    radiator = appliance_info.get("electric_radiator")
    radiator_on = smart_radiator_heating_on
    if radiator is not None:
        if not radiator_enabled:
            radiator_on = False
        if radiator_on is None:
            radiator_on = smart_temp < target
        if radiator_enabled and smart_temp <= target - 0.5:
            radiator_on = True
        elif (not radiator_enabled) or smart_temp >= target:
            radiator_on = False

        radiator_energy = (
            radiator["power_w"] / 1000
            * radiator.get("quantity", 1)
            * (0.15 if radiator_on else 0.0)
            * SIMULATION_INTERVAL_HOURS
        )
        old_energy = energy.get("electric_radiator", 0.0)
        energy["electric_radiator"] = round(radiator_energy, 4)
        if old_energy > radiator_energy:
            actions.append(
                "Smart thermostat reduced radiator operation to match the household heating target."
            )
        if occupants == 0:
            recommendations.append(
                "Home is empty: using the 16.5°C heating setback while protecting "
                "the minimum indoor-temperature target."
            )
        elif radiator_on:
            recommendations.append("Heating is active to maintain the occupied comfort target.")

    # Only non-essential flexible appliances can be adjusted by demand management.
    controllable = {
        name for name in FLEXIBLE_APPLIANCES
        if name in energy and not appliance_info.get(name, {}).get("essential", False)
    }

    if occupants == 0:
        paused = []
        for name in controllable:
            if energy.get(name, 0) > 0:
                energy[name] = 0.0
                paused.append(name.replace("_", " "))
                actions.append(
                    f"Paused {name.replace('_', ' ')} while the home was unoccupied."
                )
        if paused:
            recommendations.append(
                "Keep essential services running and avoid non-essential appliance use "
                "while the home is unoccupied."
            )

    current_kw = sum(energy.values()) / SIMULATION_INTERVAL_HOURS
    if current_kw >= PEAK_DEMAND_THRESHOLD_KW:
        reduced = []
        for name in controllable:
            value = energy.get(name, 0.0)
            if value > 0:
                energy[name] = round(value * 0.8, 4)
                reduced.append(name.replace("_", " "))
        if reduced:
            actions.append(
                "Temporarily reduced flexible loads by 20% during a high-demand interval: "
                + ", ".join(sorted(reduced)) + "."
            )
            recommendations.append(
                "Schedule flexible appliance usage at different times, where possible, to reduce peak electricity demand."
            )

    managed["total_energy_kwh"] = round(sum(energy.values()), 4)
    managed["total_power_kw"] = round(
        managed["total_energy_kwh"] / SIMULATION_INTERVAL_HOURS, 4
    )
    managed["indoor_temperature_c"] = round(smart_temp, 2)
    managed["radiator_heating_on"] = bool(radiator_on)

    saved_kwh = round(
        max(0.0, reading["total_energy_kwh"] - managed["total_energy_kwh"]), 4
    )
    if not recommendations:
        recommendations.append(
            "No control action was required. Continue monitoring household demand."
        )

    return {
        "reading": managed,
        "actions": actions,
        "recommendations": recommendations,
        "energy_saved_kwh": saved_kwh,
        "smart_radiator_heating_on": bool(radiator_on),
    }
