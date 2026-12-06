
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

# -----------------------------------------
# 1. LOAD THE ENERGY DATASET
# -----------------------------------------

# Find the main project folder
project_folder = Path(__file__).resolve().parent.parent

# Locate the CSV file
csv_file = project_folder / "data" / "paris_household_energy.csv"

# Load the dataset
data = pd.read_csv(csv_file)

# Convert timestamp into date/time format
data["timestamp"] = pd.to_datetime(data["timestamp"])

# Create the output folder if it does not exist
output_folder = project_folder / "outputs"
output_folder.mkdir(exist_ok=True)

# Display the first five records
print("\nFIRST FIVE RECORDS")
print(data.head())

# -----------------------------------------
# 2. DAILY ENERGY CONSUMPTION
# -----------------------------------------

daily_total = data["total_energy_kwh"].sum()

print("\nTOTAL DAILY ENERGY CONSUMPTION")
print(f"{daily_total:.2f} kWh")

# -----------------------------------------
# 3. ENERGY CONSUMPTION BY APPLIANCE
# -----------------------------------------

appliance_columns = [
    "refrigerator_energy_kwh",
    "television_energy_kwh",
    "led_lighting_energy_kwh",
    "electric_radiator_energy_kwh",
    "washing_machine_energy_kwh",
    "electric_kettle_energy_kwh"
]

appliance_totals = data[appliance_columns].sum()

print("\nDAILY ENERGY CONSUMPTION BY APPLIANCE")
print(appliance_totals.sort_values(ascending=False))

# -----------------------------------------
# CHART 1: ENERGY CONSUMPTION THROUGH THE DAY
# -----------------------------------------

plt.figure(figsize=(12, 6))

plt.plot(
    data["timestamp"],
    data["total_energy_kwh"],
    marker="o",
    markersize=3,
    linewidth=1.5,
    label="Total household energy"
)

plt.title("Paris Household Electricity Consumption Throughout the Day")
plt.xlabel("Time of day")
plt.ylabel("Energy consumption (kWh per 15 minutes)")
plt.xticks(rotation=45)
plt.grid(True)
plt.legend()
plt.tight_layout()

chart_file = output_folder / "daily_energy_consumption.png"
plt.savefig(chart_file)
plt.show()
plt.close()

print(f"\nChart 1 saved to: {chart_file}")

# -----------------------------------------
# CHART 2: APPLIANCE ENERGY COMPARISON
# -----------------------------------------

appliance_names = [
    "Refrigerator",
    "Television",
    "LED lighting",
    "Radiators",
    "Washing machine",
    "Kettle"
]

plt.figure(figsize=(11, 6))

plt.bar(
    appliance_names,
    appliance_totals.values,
    edgecolor="black"
)

plt.title("Daily Energy Consumption by Appliance")
plt.xlabel("Household appliances")
plt.ylabel("Energy consumption (kWh per day)")
plt.xticks(rotation=25)
plt.grid(axis="y", linestyle="--", alpha=0.5)
plt.tight_layout()

chart_file = output_folder / "appliance_energy_comparison.png"
plt.savefig(chart_file)
plt.show()
plt.close()

print(f"\nChart 2 saved to: {chart_file}")

# -----------------------------------------
# CHART 3: OCCUPANCY VS ENERGY CONSUMPTION
# -----------------------------------------

print("\nSTARTING ANALYSIS 3: OCCUPANCY VS ENERGY")

occupancy_analysis = data.groupby(
    "occupants_at_home"
)["total_energy_kwh"].mean()

print("\nAVERAGE ENERGY CONSUMPTION BY OCCUPANCY")
print(occupancy_analysis)

plt.figure(figsize=(10, 6))

occupancy_analysis.plot(
    kind="bar",
    edgecolor="black"
)

plt.title("Occupancy vs Average Energy Consumption")
plt.xlabel("Number of Occupants at Home")
plt.ylabel("Average Energy Consumption (kWh per 15 minutes)")
plt.xticks(rotation=0)
plt.grid(axis="y", linestyle="--", alpha=0.5)
plt.tight_layout()

chart_file = output_folder / "occupancy_vs_energy.png"
plt.savefig(chart_file)
plt.show()
plt.close()

print(f"\nChart 3 saved to: {chart_file}")

# -----------------------------------------
# CHART 4: OUTDOOR TEMPERATURE VS HEATING
# -----------------------------------------

print("\nSTARTING ANALYSIS 4: TEMPERATURE VS HEATING")

temperature_column = "outdoor_temperature_c"
heating_column = "electric_radiator_energy_kwh"

# Calculate the correlation between temperature
# and radiator energy consumption
temperature_correlation = data[
    [temperature_column, heating_column]
].corr().iloc[0, 1]

print("\nTEMPERATURE AND RADIATOR ENERGY CORRELATION")
print(f"Correlation: {temperature_correlation:.3f}")

plt.figure(figsize=(10, 6))

plt.scatter(
    data[temperature_column],
    data[heating_column],
    alpha=0.7
)

plt.title("Outdoor Temperature vs Radiator Energy Consumption")
plt.xlabel("Outdoor temperature (°C)")
plt.ylabel("Radiator energy consumption (kWh per 15 minutes)")
plt.grid(True, linestyle="--", alpha=0.5)
plt.tight_layout()

chart_file = output_folder / "temperature_vs_heating.png"
plt.savefig(chart_file)
plt.show()
plt.close()

print(f"\nChart 4 saved to: {chart_file}")

# -----------------------------------------
# ANALYSIS COMPLETE
# -----------------------------------------

print("\nALL FOUR CHARTS HAVE BEEN GENERATED SUCCESSFULLY!")
print(f"Charts are saved in: {output_folder}")
