
# ==========================================
# PARIS SMART HOME ENERGY SIMULATOR
# STAGE 2: REALISTIC OCCUPANCY SIMULATOR
# ==========================================

from datetime import datetime, time, timedelta
import random


# 1. HOUSEHOLD SETTINGS

TOTAL_OCCUPANTS = 4

SIMULATION_INTERVAL = 15


# 2. GENERATE RANDOM DAILY SCHEDULE

def generate_daily_schedule(simulation_date):

    # Use the date as a random seed.
    # This makes the same date produce the same schedule.

    rng = random.Random(simulation_date.toordinal())

    # Check whether it is a weekend

    is_weekend = simulation_date.weekday() >= 5

    if is_weekend:

        departure_minutes = rng.randrange(570, 631, 15)

        return_minutes = rng.randrange(720, 781, 15)

        return {
            "is_weekend": True,
            "departure": departure_minutes,
            "return": return_minutes
        }

    else:

        departure_minutes = rng.randrange(450, 511, 15)

        first_return_minutes = rng.randrange(870, 931, 15)

        full_return_minutes = rng.randrange(1050, 1111, 15)

        return {
            "is_weekend": False,
            "departure": departure_minutes,
            "first_return": first_return_minutes,
            "full_return": full_return_minutes
        }


# 3. CALCULATE PEOPLE AT HOME

def get_occupants_at(timestamp, schedule):

    current_minutes = timestamp.hour * 60 + timestamp.minute

    if schedule["is_weekend"]:

        if (
            schedule["departure"]
            <= current_minutes
            < schedule["return"]
        ):
            return 2

        return TOTAL_OCCUPANTS

    else:

        if current_minutes < schedule["departure"]:
            return TOTAL_OCCUPANTS

        elif current_minutes < schedule["first_return"]:
            return 0

        elif current_minutes < schedule["full_return"]:
            return 2

        else:
            return TOTAL_OCCUPANTS


# 4. GENERATE OCCUPANCY DATA FOR ONE DAY

def generate_daily_occupancy(simulation_date):

    occupancy_records = []

    start_time = datetime.combine(
        simulation_date,
        time(0, 0)
    )

    # Generate one random schedule for this day

    daily_schedule = generate_daily_schedule(simulation_date)

    # Generate 96 records (24 hours x 4 intervals)

    for interval in range(96):

        current_time = start_time + timedelta(
            minutes=SIMULATION_INTERVAL * interval
        )

        occupants = get_occupants_at(
            current_time,
            daily_schedule
        )

        record = {
            "timestamp": current_time,
            "occupants_at_home": occupants
        }

        occupancy_records.append(record)

    return occupancy_records


# 5. VALIDATE OCCUPANCY DATA

def validate_occupancy(records):

    if len(records) != 96:
        return False

    for record in records:

        occupants = record["occupants_at_home"]

        if occupants < 0 or occupants > TOTAL_OCCUPANTS:
            return False

    return True
