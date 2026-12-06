
# ==========================================
# PARIS SMART HOME ENERGY SIMULATOR
# STAGE 5: DATASET GENERATION
# ==========================================

import csv
from pathlib import Path


# 1. COMBINE ALL SIMULATION DATA

def combine_simulation_data(
    household,
    occupancy_records,
    weather_records,
    energy_records
):

    dataset = []

    # Check that all three datasets have
    # the same number of records.

    if not (
        len(occupancy_records)
        == len(weather_records)
        == len(energy_records)
    ):
        raise ValueError(
            "The simulation datasets have different lengths."
        )

    # Combine records using their timestamps.

    for occupancy, weather, energy in zip(
        occupancy_records,
        weather_records,
        energy_records
    ):

        timestamp = occupancy["timestamp"]

        if not (
            timestamp == weather["timestamp"]
            == energy["timestamp"]
        ):
            raise ValueError(
                "Simulation timestamps do not match."
            )

        row = {
            "timestamp": timestamp.strftime("%Y-%m-%d %H:%M"),
            "household_id": household["household_id"],
            "location": household["location"],
            "occupants_at_home": occupancy["occupants_at_home"],
            "outdoor_temperature_c": weather["outdoor_temperature_c"]
        }

        # Add individual appliance consumption.

        for appliance, consumption in energy[
            "appliance_energy_kwh"
        ].items():

            row[f"{appliance}_energy_kwh"] = consumption

        # Add total household consumption.

        row["total_energy_kwh"] = energy["total_energy_kwh"]

        dataset.append(row)

    return dataset


# 2. EXPORT DATASET TO CSV

def export_dataset(dataset, filename):

    if not dataset:
        raise ValueError("Cannot export an empty dataset.")

    # Create the output folder automatically.

    output_path = Path(filename)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Get the column names from the first record.

    fieldnames = list(dataset[0].keys())

    # Write the dataset to a CSV file.

    with open(
        output_path,
        mode="w",
        newline="",
        encoding="utf-8"
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        writer.writerows(dataset)

    return output_path


# 3. VALIDATE THE FINAL DATASET

def validate_dataset(dataset):

    if len(dataset) != 96:
        return False

    for row in dataset:

        if row["occupants_at_home"] < 0:
            return False

        if row["total_energy_kwh"] < 0:
            return False

    return True
