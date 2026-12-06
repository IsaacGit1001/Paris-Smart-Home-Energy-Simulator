
# ==========================================
# PARIS SMART HOME ENERGY SIMULATOR
# STAGE 3: PARIS WEATHER SIMULATOR
# ==========================================

from datetime import datetime, time, timedelta
import random
import math


# 1. WEATHER SIMULATION SETTINGS

SIMULATION_INTERVAL = 15


# 2. ILLUSTRATIVE MONTHLY TEMPERATURE PROFILES
# These are simulation assumptions, not live observations.

MONTHLY_BASE_TEMPERATURE = {
    1: 5,    # January
    2: 6,    # February
    3: 10,   # March
    4: 13,   # April
    5: 17,   # May
    6: 21,   # June
    7: 24,   # July
    8: 23,   # August
    9: 19,   # September
    10: 14,  # October
    11: 9,   # November
    12: 6    # December
}


# 3. GENERATE WEATHER DATA FOR ONE DAY

def generate_daily_weather(simulation_date):

    weather_records = []

    # Use the date to make results repeatable

    rng = random.Random(simulation_date.toordinal())

    # Get the average temperature for the month

    base_temperature = MONTHLY_BASE_TEMPERATURE[
        simulation_date.month
    ]

    # Start at midnight

    start_time = datetime.combine(
        simulation_date,
        time(0, 0)
    )

    # Generate 96 records

    for interval in range(96):

        current_time = start_time + timedelta(
            minutes=SIMULATION_INTERVAL * interval
        )

        # Calculate time of day in hours

        hour = (
            current_time.hour
            + current_time.minute / 60
        )

        # Simulate daily temperature changes
        # Warmest part of the day is approximately 15:00

        daily_variation = 4 * math.sin(
            2 * math.pi * (hour - 9) / 24
        )

        # Add small random variation

        random_variation = rng.uniform(-1.5, 1.5)

        temperature = (
            base_temperature
            + daily_variation
            + random_variation
        )

        # Round temperature to one decimal place

        temperature = round(temperature, 1)

        # Store weather information

        record = {
            "timestamp": current_time,
            "outdoor_temperature_c": temperature
        }

        weather_records.append(record)

    return weather_records


# 4. VALIDATE WEATHER DATA

def validate_weather(records):

    if len(records) != 96:
        return False

    for record in records:

        temperature = record["outdoor_temperature_c"]

        if not isinstance(temperature, (int, float)):
            return False

    return True
