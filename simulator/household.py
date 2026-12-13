
# ==========================================
# PARIS SMART HOME ENERGY SIMULATOR
# STAGE 1: HOUSEHOLD CONFIGURATION
# ==========================================

# 1. HOUSEHOLD INFORMATION

household = {
    "household_id": "HOME_001",
    "location": "Paris, France",
    "household_type": "family_home",
    "number_of_occupants": 4,
    "number_of_bedrooms": 3,
    "number_of_rooms": 5,
    "heating_system": "electric_radiator",
    "has_air_conditioner": True,
    "simulation_interval_minutes": 15
}


# 2. HOUSEHOLD APPLIANCES

appliances = [

    {"name": "refrigerator", "power_w": 150, "quantity": 1, "essential": True},
    {"name": "television", "power_w": 100, "quantity": 1, "essential": False},
    {"name": "led_lighting", "power_w": 10, "quantity": 8, "essential": False},
    {"name": "electric_radiator", "power_w": 1500, "quantity": 3, "essential": True},
    {"name": "washing_machine", "power_w": 2000, "quantity": 1, "essential": False},
    {"name": "electric_kettle", "power_w": 2000, "quantity": 1, "essential": False},
    {"name": "dishwasher", "power_w": 1800, "quantity": 1, "essential": False},
    {"name": "microwave", "power_w": 1200, "quantity": 1, "essential": False},
    {"name": "electric_oven", "power_w": 2500, "quantity": 1, "essential": False},
    {"name": "water_heater", "power_w": 2000, "quantity": 1, "essential": True},

    # Five additional appliances

    {"name": "hot_plate_cooker", "power_w": 2000, "quantity": 1, "essential": False},
    {"name": "iron", "power_w": 1800, "quantity": 1, "essential": False},
    {"name": "laptop", "power_w": 65, "quantity": 2, "essential": False},
    {"name": "air_conditioner", "power_w": 1500, "quantity": 1, "essential": False},
    {"name": "hair_dryer", "power_w": 1800, "quantity": 1, "essential": False}
]


# 3. VALIDATE HOUSEHOLD INFORMATION

def validate_household():

    if household["number_of_occupants"] <= 0:
        return False

    if household["number_of_bedrooms"] <= 0:
        return False

    if household["simulation_interval_minutes"] <= 0:
        return False

    for appliance in appliances:

        if appliance["power_w"] <= 0:
            return False

        if appliance["quantity"] <= 0:
            return False

    return True
