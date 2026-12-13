from datetime import date, datetime, time, timedelta
import random

TOTAL_OCCUPANTS = 4
SIMULATION_INTERVAL = 15


def generate_daily_schedule(simulation_date):
    """
    Build a repeatable daily occupancy schedule for four household members.

    Weekdays: everyone leaves in the morning; two people return in the
    afternoon; everyone is home in the evening.

    Weekends: the household may have a short period when all four are away,
    followed by a period with two people home, then everyone returns.

    Departure/return times vary slightly by date, but remain fixed for that
    date and do not change on Streamlit reruns.
    """
    if isinstance(simulation_date, datetime):
        simulation_date = simulation_date.date()

    rng = random.Random(simulation_date.toordinal())
    is_weekend = simulation_date.weekday() >= 5

    if is_weekend:
        departure = rng.randint(9 * 60, 10 * 60)          # 09:00–10:00
        all_away_start = rng.randint(12 * 60, 13 * 60)    # 12:00–13:00
        two_return = rng.randint(14 * 60, 15 * 60)        # 14:00–15:00
        everyone_return = rng.randint(18 * 60, 19 * 60)   # 18:00–19:00

        # Four home -> two home -> zero home -> two home -> four home.
        return [
            (0, departure, 4),
            (departure, all_away_start, 2),
            (all_away_start, two_return, 0),
            (two_return, everyone_return, 2),
            (everyone_return, 24 * 60, 4),
        ]

    departure = rng.randint(7 * 60 + 30, 8 * 60 + 30)       # 07:30–08:30
    first_return = rng.randint(15 * 60, 16 * 60)            # 15:00–16:00
    everyone_return = rng.randint(18 * 60, 19 * 60)         # 18:00–19:00

    # Four home -> nobody home -> two home -> four home.
    return [
        (0, departure, 4),
        (departure, first_return, 0),
        (first_return, everyone_return, 2),
        (everyone_return, 24 * 60, 4),
    ]


def get_occupants_at(timestamp, schedule):
    """Return the number of people home at a given timestamp."""
    minute_of_day = timestamp.hour * 60 + timestamp.minute

    for start_minute, end_minute, occupants in schedule:
        if start_minute <= minute_of_day < end_minute:
            return occupants

    return TOTAL_OCCUPANTS


def generate_daily_occupancy(simulation_date):
    """Generate 96 occupancy readings, one for each 15-minute interval."""
    if isinstance(simulation_date, datetime):
        simulation_date = simulation_date.date()

    schedule = generate_daily_schedule(simulation_date)
    midnight = datetime.combine(simulation_date, time.min)
    records = []

    for interval in range(96):
        timestamp = midnight + timedelta(minutes=interval * SIMULATION_INTERVAL)
        records.append({
            "timestamp": timestamp,
            "occupants_at_home": get_occupants_at(timestamp, schedule),
        })

    return records


def validate_occupancy(records):
    """Check that a daily occupancy profile contains 96 valid readings."""
    if len(records) != 96:
        return False

    for record in records:
        occupants = record.get("occupants_at_home")
        if not isinstance(occupants, int) or not 0 <= occupants <= TOTAL_OCCUPANTS:
            return False

    return True
