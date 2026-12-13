
from datetime import datetime

from household import appliances, validate_household
from energy_engine import generate_live_reading

# Check household configuration
if not validate_household():
    raise ValueError("Household configuration is invalid.")

# Generate one simulated reading at 07:00
timestamp = datetime(2026, 12, 12, 7, 0)

reading = generate_live_reading(
    appliances=appliances,
    timestamp=timestamp,
    occupants=4,
    outdoor_temperature=8
)

# Display results
print("\n===== LIVE ENERGY READING =====")
print("Time:", reading["timestamp"])
print("Occupants:", reading["occupants_at_home"])
print("Temperature:", reading["outdoor_temperature_c"], "°C")

print("\nAppliance consumption:")

for appliance, energy in reading["appliance_energy_kwh"].items():
    print(f"{appliance}: {energy} kWh")

print("\nTotal energy:", reading["total_energy_kwh"], "kWh")
print("Power demand:", reading["total_power_kw"], "kW")
