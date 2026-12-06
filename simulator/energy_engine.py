
# ==========================================
# PARIS SMART HOME ENERGY SIMULATOR
# STAGE 4: ENERGY CONSUMPTION ENGINE
# ==========================================


# 1. SIMULATION SETTINGS

SIMULATION_INTERVAL_HOURS = 15 / 60


# 2. CALCULATE APPLIANCE OPERATING FRACTION

def get_operating_fraction(
    appliance_name,
    timestamp,
    occupants,
    outdoor_temperature
):

    hour = timestamp.hour
    minute = timestamp.minute

    # Refrigerator operates throughout the day.
    # 35% represents its average compressor duty cycle.

    if appliance_name == "refrigerator":
        return 0.35

    # Television operates mainly in the evening.

    elif appliance_name == "television":

        if occupants > 0 and 17 <= hour < 23:
            return 0.75

        return 0

    # Lights are used when people are home
    # during early morning and evening hours.

    elif appliance_name == "led_lighting":

        if occupants > 0 and (hour >= 18 or hour < 7):
            return 0.80

        return 0

    # Radiators respond to outdoor temperature.
    # The model assumes a simplified heating demand.

    elif appliance_name == "electric_radiator":

        heating_demand = max(
            0,
            min(1, (20 - outdoor_temperature) / 20)
        ) * 0.20

        if occupants == 0:
            heating_demand *= 0.25

        return heating_demand

    # Washing machine runs during two 15-minute
    # intervals at 10:00 and 10:15 when someone is home.

    elif appliance_name == "washing_machine":

        if occupants > 0 and hour == 10 and minute in [0, 15]:
            return 0.80

        return 0

    # Kettle operates briefly during morning
    # and evening routines.

    elif appliance_name == "electric_kettle":

        if occupants > 0 and hour in [7, 19] and minute == 0:
            return 0.20

        return 0

    # Unknown appliances remain switched off
    # until an operating rule is added.

    return 0


# 3. CALCULATE ENERGY FOR ONE APPLIANCE

def calculate_appliance_energy(
    appliance,
    timestamp,
    occupants,
    outdoor_temperature
):

    name = appliance["name"]

    power_w = appliance["power_w"]

    quantity = appliance["quantity"]

    operating_fraction = get_operating_fraction(
        name,
        timestamp,
        occupants,
        outdoor_temperature
    )

    # Convert watts to kilowatts

    power_kw = power_w / 1000

    # Calculate energy consumed in kWh

    energy_kwh = (
        power_kw
        * quantity
        * operating_fraction
        * SIMULATION_INTERVAL_HOURS
    )

    return round(energy_kwh, 4)


# 4. CALCULATE TOTAL HOUSEHOLD ENERGY

def calculate_interval_energy(
    appliances,
    timestamp,
    occupants,
    outdoor_temperature
):

    appliance_breakdown = {}

    total_energy = 0

    for appliance in appliances:

        name = appliance["name"]

        energy = calculate_appliance_energy(
            appliance,
            timestamp,
            occupants,
            outdoor_temperature
        )

        appliance_breakdown[name] = energy

        total_energy += energy

    return {
        "timestamp": timestamp,
        "occupants_at_home": occupants,
        "outdoor_temperature_c": outdoor_temperature,
        "appliance_energy_kwh": appliance_breakdown,
        "total_energy_kwh": round(total_energy, 4)
    }


# 5. GENERATE DAILY ENERGY RECORDS

def generate_daily_energy(
    appliances,
    occupancy_records,
    weather_records
):

    energy_records = []

    if len(occupancy_records) != len(weather_records):
        raise ValueError(
            "Occupancy and weather records must have equal lengths."
        )

    for occupancy, weather in zip(
        occupancy_records,
        weather_records
    ):

        if occupancy["timestamp"] != weather["timestamp"]:
            raise ValueError(
                "Occupancy and weather timestamps do not match."
            )

        timestamp = occupancy["timestamp"]

        occupants = occupancy["occupants_at_home"]

        temperature = weather["outdoor_temperature_c"]

        energy_record = calculate_interval_energy(
            appliances,
            timestamp,
            occupants,
            temperature
        )

        energy_records.append(energy_record)

    return energy_records


# 6. VALIDATE ENERGY RECORDS

def validate_energy(records):

    if len(records) != 96:
        return False

    for record in records:

        if record["total_energy_kwh"] < 0:
            return False

    return True
