
# ==========================================
# PARIS SMART HOME ENERGY SIMULATOR
# MAIN PROGRAM
# ==========================================


from occupancy import (
    generate_daily_occupancy,
    validate_occupancy,
    generate_daily_schedule
)




from weather import (
    generate_daily_weather,
    validate_weather
)



from energy_engine import (
    generate_daily_energy,
    validate_energy
)


from dataset import (
    combine_simulation_data,
    export_dataset,
    validate_dataset
)


# Import household information

from household import household, appliances, validate_household


# Check household configuration

print("\n================================")
print(" PARIS SMART HOME ENERGY SIMULATOR")
print("================================\n")

if validate_household():

    print("HOUSEHOLD CONFIGURATION SUCCESSFUL!")

else:

    print("ERROR: HOUSEHOLD CONFIGURATION IS INVALID!")


# Display household information

print("\nHOUSEHOLD INFORMATION")
print("-----------------------------")

for key, value in household.items():

    print(f"{key}: {value}")


# Display household appliances

print("\nAPPLIANCES IN THE HOUSE")
print("-----------------------------")

for appliance in appliances:

    print(
        appliance["name"],
        "-",
        appliance["power_w"],
        "Watts",
        "- Quantity:",
        appliance["quantity"]
    )


# Count appliance types

print("\nTOTAL APPLIANCE TYPES:", len(appliances))


print("\nSTAGE 1 TEST COMPLETED!")








# ==========================================
# STAGE 2: OCCUPANCY SIMULATION
# ==========================================

from datetime import date


# Generate occupancy data for today

today = date.today()


# Generate the household's daily schedule

daily_schedule = generate_daily_schedule(today)


# Display the random schedule

print("\nRANDOM HOUSEHOLD SCHEDULE")
print("-----------------------------")

for activity, minutes in daily_schedule.items():

    if activity == "is_weekend":
        continue

    hours = minutes // 60
    remaining_minutes = minutes % 60

    print(
        activity,
        ":",
        f"{hours:02d}:{remaining_minutes:02d}"
    )


occupancy_data = generate_daily_occupancy(today)


# Validate the generated data

if validate_occupancy(occupancy_data):

    print("\nOCCUPANCY SIMULATION SUCCESSFUL!")

else:

    print("\nERROR: INVALID OCCUPANCY DATA!")


# Display the number of records

print("\nTOTAL OCCUPANCY RECORDS:",
      len(occupancy_data))


# Display selected occupancy records

print("\nOCCUPANCY SCHEDULE")
print("-----------------------------")

for record in occupancy_data:

    hour = record["timestamp"].hour

    if hour in [7, 8, 12, 15, 18, 20, 22] and record["timestamp"].minute == 0:

        print(
            record["timestamp"].strftime("%H:%M"),
            "-",
            record["occupants_at_home"],
            "people at home"
        )


print("\nSTAGE 2 TEST COMPLETED!")




# ==========================================
# STAGE 3: PARIS WEATHER SIMULATION
# ==========================================

# Generate weather data for the same date

weather_data = generate_daily_weather(today)


# Validate weather data

if validate_weather(weather_data):

    print("\nWEATHER SIMULATION SUCCESSFUL!")

else:

    print("\nERROR: INVALID WEATHER DATA!")


# Display total weather records

print("\nTOTAL WEATHER RECORDS:", len(weather_data))


# Display selected temperature records

print("\nPARIS OUTDOOR TEMPERATURE")
print("-----------------------------")

for record in weather_data:

    timestamp = record["timestamp"]

    if (
        timestamp.hour in [0, 6, 9, 12, 15, 18, 21, 23]
        and timestamp.minute == 0
    ):

        print(
            timestamp.strftime("%H:%M"),
            "-",
            record["outdoor_temperature_c"],
            "°C"
        )


print("\nSTAGE 3 TEST COMPLETED!")




# ==========================================
# STAGE 4: APPLIANCE ENERGY SIMULATION
# ==========================================

# Generate energy consumption records

energy_data = generate_daily_energy(
    appliances,
    occupancy_data,
    weather_data
)


# Validate energy records

if validate_energy(energy_data):

    print("\nENERGY SIMULATION SUCCESSFUL!")

else:

    print("\nERROR: INVALID ENERGY DATA!")


# Display number of energy records

print("\nTOTAL ENERGY RECORDS:", len(energy_data))


# Calculate total daily energy consumption

daily_energy = sum(
    record["total_energy_kwh"]
    for record in energy_data
)

print("\nTOTAL DAILY ENERGY CONSUMPTION:")
print(round(daily_energy, 3), "kWh")


# Calculate energy consumption by appliance

print("\nENERGY CONSUMPTION BY APPLIANCE")
print("-----------------------------")

for appliance in appliances:

    name = appliance["name"]

    appliance_total = sum(
        record["appliance_energy_kwh"][name]
        for record in energy_data
    )

    print(
        name,
        ":",
        round(appliance_total, 3),
        "kWh"
    )


# Display selected 15-minute records

print("\nSELECTED ENERGY RECORDS")
print("-----------------------------")

for record in energy_data:

    timestamp = record["timestamp"]

    if (
        timestamp.hour in [7, 8, 12, 15, 18, 20, 22, 23]
        and timestamp.minute == 0
    ):

        print(
            timestamp.strftime("%H:%M"),
            "| Occupants:",
            record["occupants_at_home"],
            "| Temperature:",
            record["outdoor_temperature_c"],
            "°C | Energy:",
            record["total_energy_kwh"],
            "kWh"
        )


print("\nSTAGE 4 TEST COMPLETED!")




# ==========================================
# STAGE 5: ENERGY DATASET GENERATION
# ==========================================

# Combine household, occupancy, weather
# and energy consumption information.

final_dataset = combine_simulation_data(
    household,
    occupancy_data,
    weather_data,
    energy_data
)


# Validate the final dataset.

if validate_dataset(final_dataset):

    print("\nDATASET VALIDATION SUCCESSFUL!")

else:

    print("\nERROR: DATASET VALIDATION FAILED!")


# Export the dataset to CSV.

output_file = export_dataset(
    final_dataset,
    "data/paris_household_energy.csv"
)


# Display dataset information.

print("\nDATASET GENERATION COMPLETED!")

print("TOTAL DATA RECORDS:", len(final_dataset))

print("OUTPUT FILE:", output_file)


# Display the first five records.

print("\nFIRST FIVE DATASET RECORDS")
print("-----------------------------")

for row in final_dataset[:5]:

    print(row)


print("\nSTAGE 5 TEST COMPLETED!")
