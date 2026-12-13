# PARIS SMART HOME ENERGY SIMULATOR
# STAGE 4: ENERGY CONSUMPTION ENGINE

SIMULATION_INTERVAL_HOURS = 0.25


def get_operating_fraction(appliance_name, timestamp, occupants, outdoor_temperature, indoor_temperature=None, radiator_heating_on=None):
    """Return the share of the interval for which an appliance is operating."""
    hour, minute = timestamp.hour, timestamp.minute
    at_home = occupants > 0

    if appliance_name == "refrigerator":
        return 0.35

    if appliance_name == "television":
        return 0.75 if at_home and 18 <= hour < 22 else 0.0

    if appliance_name == "led_lighting":
        return 0.80 if at_home and (hour >= 18 or hour < 7) else 0.0

    if appliance_name == "electric_radiator":
        # Hysteresis: start heating below 19°C; stop at/above 21°C.
        # The dashboard passes the controller state from one interval to the next.
        if radiator_heating_on is False:
            return 0.0
        if radiator_heating_on is True:
            return 0.15
        # Fallback for non-live callers that do not provide controller state.
        if indoor_temperature is None:
            return 0.0
        return 0.15 if indoor_temperature < 21.0 else 0.0

    if appliance_name == "washing_machine":
        return 0.80 if at_home and hour == 10 and minute in (0, 15) else 0.0

    if appliance_name == "electric_kettle":
        return 0.20 if at_home and hour in (7, 19) and minute == 0 else 0.0

    if appliance_name == "dishwasher":
        return 0.80 if at_home and hour == 21 and minute in (0, 15) else 0.0

    if appliance_name == "microwave":
        return 0.50 if at_home and hour in (7, 12, 19) and minute == 0 else 0.0

    if appliance_name in ("electric_oven", "oven"):
        return 0.80 if at_home and hour == 18 and minute == 0 else 0.0

    if appliance_name == "water_heater":
        return 0.50 if hour in (6, 7, 18, 19) and minute == 0 else 0.0

    if appliance_name in ("hot_plate_cooker", "hot_plate"):
        return 0.70 if at_home and ((hour == 12 and minute in (0, 15)) or (hour == 19 and minute in (0, 15))) else 0.0

    if appliance_name == "iron":
        return 0.70 if at_home and hour == 17 and minute == 0 else 0.0

    if appliance_name == "laptop":
        return 0.60 if at_home and 8 <= hour < 22 else 0.0

    if appliance_name in ("air_conditioner", "ac"):
        return 0.75 if at_home and outdoor_temperature > 24 else 0.0

    if appliance_name == "hair_dryer":
        return 0.70 if at_home and hour in (7, 20) and minute == 0 else 0.0

    # Unknown appliances are deliberately not assigned an invented schedule.
    return 0.0


def calculate_appliance_energy(
    appliance, timestamp, occupants, outdoor_temperature,
    indoor_temperature=None, radiator_heating_on=None
):
    fraction = get_operating_fraction(
        appliance["name"], timestamp, occupants, outdoor_temperature,
        indoor_temperature, radiator_heating_on
    )
    power_kw = appliance["power_w"] / 1000
    return round(
        power_kw * appliance["quantity"] * fraction * SIMULATION_INTERVAL_HOURS,
        4,
    )


def calculate_interval_energy(
    appliances, timestamp, occupants, outdoor_temperature,
    indoor_temperature=None, radiator_heating_on=None
):
    breakdown = {}
    total = 0.0
    for appliance in appliances:
        name = appliance["name"]
        energy = calculate_appliance_energy(
            appliance, timestamp, occupants, outdoor_temperature,
            indoor_temperature, radiator_heating_on
        )
        breakdown[name] = energy
        total += energy

    total = round(total, 4)
    return {
        "timestamp": timestamp,
        "occupants_at_home": occupants,
        "outdoor_temperature_c": outdoor_temperature,
        "indoor_temperature_c": indoor_temperature,
        "radiator_heating_on": radiator_heating_on,
        "appliance_energy_kwh": breakdown,
        "total_energy_kwh": total,
        "total_power_kw": round(total / SIMULATION_INTERVAL_HOURS, 4),
    }


def generate_daily_energy(appliances, occupancy_records, weather_records):
    if len(occupancy_records) != len(weather_records):
        raise ValueError("Occupancy and weather records must have equal lengths.")
    records = []
    for occupancy, weather in zip(occupancy_records, weather_records):
        if occupancy["timestamp"] != weather["timestamp"]:
            raise ValueError("Occupancy and weather timestamps do not match.")
        records.append(calculate_interval_energy(
            appliances,
            occupancy["timestamp"],
            occupancy["occupants_at_home"],
            weather["outdoor_temperature_c"],
        ))
    return records


def validate_energy(records):
    return len(records) == 96 and all(r["total_energy_kwh"] >= 0 for r in records)


def generate_live_reading(
    appliances, timestamp, occupants, outdoor_temperature,
    indoor_temperature=None, radiator_heating_on=None
):
    return calculate_interval_energy(
        appliances, timestamp, occupants, outdoor_temperature,
        indoor_temperature, radiator_heating_on
    )


def generate_comparison_reading(
    appliances, timestamp, occupants, outdoor_temperature, enabled_appliances=None
):
    from simulator.energy_manager import manage_energy
    conventional = generate_live_reading(
        appliances, timestamp, occupants, outdoor_temperature
    )
    if enabled_appliances is not None:
        for name, enabled in enabled_appliances.items():
            if not enabled:
                conventional["appliance_energy_kwh"][name] = 0.0
        conventional["total_energy_kwh"] = round(
            sum(conventional["appliance_energy_kwh"].values()), 4
        )
        conventional["total_power_kw"] = round(
            conventional["total_energy_kwh"] / SIMULATION_INTERVAL_HOURS, 4
        )
    return conventional, manage_energy(conventional, appliances)
