# import our models from the other file
from alchemyBase import Base, Habitat, Diet, FeedingSchedule, Employee, EmployeeShift, ShiftSwap, Animal, AnimalNeed
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# this is our "connection" to the database
with open("pw.txt", "r") as f:
    password = f.read().strip()

# Create "engine" using connection string.
engine = create_engine(f'postgresql://neondb_owner:{password}@ep-tiny-wind-bdlre029.c-8.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require')

# Now a session to start working with the database
Session = sessionmaker(bind=engine)
session = Session(expire_on_commit=False)

habitats = [
    Habitat(habitat_id=1, habitat_name="Rugged Mountains", temperature=30.0, humidity=45, light_level="Medium", interactive=False, location="Middle"),
    Habitat(habitat_id=2, habitat_name="Polar Circle", temperature=32.0, humidity=60, light_level="Medium", interactive=False, location="East Zone"),
    Habitat(habitat_id=3, habitat_name="Tropic Zone", temperature=85.0, humidity=80, light_level="Medium", interactive=True, location="West Zone"),
    Habitat(habitat_id=4, habitat_name="Temperate Territory", temperature=75.0, humidity=70, light_level="High", interactive=False, location="East Zone"),
    Habitat(habitat_id=5, habitat_name="Central Garden", temperature=65.0, humidity=55, light_level="High", interactive=True, location="Center"),
]
session.add_all(habitats)

diets = [
    Diet(diet_id=1, diet_group="Carnivore", food_items="Sheep meat"),
    Diet(diet_id=2, diet_group="Carnivore", food_items="Salmon, seal blubber, and beef"),
    Diet(diet_id=3, diet_group="Carnivore", food_items="Frozen-thawed rats"),
    Diet(diet_id=4, diet_group="Piscivore", food_items="Capelin and krill"),
    Diet(diet_id=5, diet_group="Piscivore", food_items="Herring, mackerel, and squid"),
    Diet(diet_id=6, diet_group="Omnivore", food_items="Leaves and grass"),
]
session.add_all(diets)

feeding_schedules = [
    FeedingSchedule(feeding_schedule_id=1, feeding_times="Every day at 9:00 AM and 4:00 PM"),
    FeedingSchedule(feeding_schedule_id=2, feeding_times="Every day at 10:00 AM"),
    FeedingSchedule(feeding_schedule_id=3, feeding_times="Every Sunday at 2:00 PM"),
    FeedingSchedule(feeding_schedule_id=4, feeding_times="Every day at 8:00 AM, 12:00 PM, and 5:00 PM"),
    FeedingSchedule(feeding_schedule_id=5, feeding_times="Every day at 11:00 AM and 3:00 PM"),
]
session.add_all(feeding_schedules)

animals = [
    Animal(animal_id=1, habitat_id=1, diet_id=1, feeding_schedule_id=1, species="Mammal", name="Meimei", date_of_birth="12/30/2020", animal_desc="Baby female snow leopard", weight=50.0),
    Animal(animal_id=2, habitat_id=2, diet_id=2, feeding_schedule_id=2, species="Mammal", name="Nanook", date_of_birth="03/14/2015", animal_desc="Adult male polar bear", weight=1050.0),
    Animal(animal_id=3, habitat_id=3, diet_id=3, feeding_schedule_id=3, species="Reptile", name="Slinky", date_of_birth="06/02/2019", animal_desc="Green tree python", weight=3.5),
    Animal(animal_id=4, habitat_id=4, diet_id=4, feeding_schedule_id=4, species="Bird", name="Pip", date_of_birth="01/20/2022", animal_desc="Young gentoo penguin", weight=12.0),
    Animal(animal_id=5, habitat_id=5, diet_id=5, feeding_schedule_id=5, species="Mammal", name="Sunny", date_of_birth="07/09/2017", animal_desc="Adult female California sea lion", weight=210.0),
]
session.add_all(animals) # no sql required...

animal_needs = [
    AnimalNeed(need_id=1, animal_id=1, need_desc="Still nursing", care_instructions="Supplement with formula at morning feeding"),
    AnimalNeed(need_id=2, animal_id=2, need_desc="Arthritis in back legs", care_instructions="Give joint supplement with food and limit climbing"),
    AnimalNeed(need_id=3, animal_id=3, need_desc="Shedding problems", care_instructions="Keep humidity above 75% and check skin weekly"),
    AnimalNeed(need_id=4, animal_id=4, need_desc="Healing flipper injury", care_instructions="Keep out of deep pool until vet clears"),
    AnimalNeed(need_id=5, animal_id=5, need_desc="Cataract in left eye", care_instructions="Hand-feed from her right side"),
]
session.add_all(animal_needs)

employees = [
    Employee(employee_id=1, employee_name="Kyla", phone_number="302-555-0101", email="kyla@mmconservatory.org", employee_type="CEO", employee_availability="Monday-Friday", login_username="mamdaniismypresident", login_password="password"),
    Employee(employee_id=2, employee_name="Sharlene", phone_number="302-555-0102", email="shar@mmconservatory.org", employee_type="Zookeeper", employee_availability="Monday-Thursday", login_username="scampo", login_password="password"),
    Employee(employee_id=3, employee_name="Steven", phone_number="302-555-0103", email="stev@mmconservatory.org", employee_type="Zookeeper", employee_availability="Tuesday-Saturday", login_username="schand", login_password="password"),
    Employee(employee_id=4, employee_name="Michael", phone_number="302-555-0104", email="mich@mmconservatory.org", employee_type="Zookeeper", employee_availability="Wednesday-Sunday", login_username="mmatar", login_password="password"),
    Employee(employee_id=5, employee_name="Kitty", phone_number="302-555-0105", email="kitt@mmconservatory.org", employee_type="Zookeeper", employee_availability="Monday-Friday", login_username="kmarsh", login_password="password"),
]
session.add_all(employees)

employee_shifts = [
    EmployeeShift(shift_id=1, employee_id=1, habitat_id=1, date="12/05/2026", start_time="09:00", duration=8, present=True),
    EmployeeShift(shift_id=2, employee_id=2, habitat_id=2, date="12/05/2026", start_time="07:00", duration=8, present=True),
    EmployeeShift(shift_id=3, employee_id=3, habitat_id=3, date="12/06/2026", start_time="10:00", duration=6, present=False),
    EmployeeShift(shift_id=4, employee_id=4, habitat_id=4, date="12/06/2026", start_time="08:00", duration=8, present=False),
    EmployeeShift(shift_id=5, employee_id=5, habitat_id=5, date="12/07/2026", start_time="09:00", duration=8, present=False),
]
session.add_all(employee_shifts)

shift_swaps = [
    ShiftSwap(swap_id=1, offered_shift_id=2, requested_shift_id=4, request_status="Pending", requester_id = 2, recipient_id = 4),
    ShiftSwap(swap_id=2, offered_shift_id=3, requested_shift_id=5, request_status="Pending", requester_id = 3, recipient_id = 5),
    ShiftSwap(swap_id=3, offered_shift_id=4, requested_shift_id=1, request_status="Rejected", requester_id = 4, recipient_id = 1),
    ShiftSwap(swap_id=4, offered_shift_id=5, requested_shift_id=2, request_status="Rejected", requester_id = 5, recipient_id = 2),
    ShiftSwap(swap_id=5, offered_shift_id=1, requested_shift_id=3, request_status="Cancelled", requester_id = 1, recipient_id = 3),
]
session.add_all(shift_swaps)

# Commit to db
session.commit()

# Generate new id's
id_columns = [
    ("Habitats", "habitat_id"),
    ("Diets", "diet_id"),
    ("Feeding Schedules", "feeding_schedule_id"),
    ("Animals", "animal_id"),
    ("Animal Needs", "need_id"),
    ("Employees", "employee_id"),
    ("Employee Shifts", "shift_id"),
    ("Shift Swaps", "swap_id"),
]
for table, column in id_columns:
    session.execute(text(
        f"SELECT setval(pg_get_serial_sequence('\"{table}\"', '{column}'), "
        f"(SELECT MAX(\"{column}\") FROM \"{table}\"))"
    ))
session.commit()
