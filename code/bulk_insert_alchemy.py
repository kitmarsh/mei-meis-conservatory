# import our models from the other file
from alchemyBase import Base, Habitat, Diet, FeedingSchedule, Employee, EmployeeShift, ShiftSwap, Animal, AnimalNeed
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# to show the sql that is running
import logging

logging.basicConfig()
logging.getLogger("sqlalchemy.engine").setLevel(logging.INFO)

# this is our "connection" to the database
with open("pw.txt", "r") as f:
    password = f.read().strip()

# Create "engine" using connection string.
engine = create_engine(f'postgresql://neondb_owner:{password}@ep-wandering-dust-bd5i971w.c-8.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require')


# Now a session to start working with the database
Session = sessionmaker(bind=engine)
session = Session(expire_on_commit=False)

animals = [
    Animal(animal_id=1, habitat_id=1, diet_id=1, feeding_schedule_id=1, species="Mammal", name="Meimei", date_of_birth="12/30/2020", animal_desc="Baby female snow leopard", weight=120.0),
]
session.add_all(animals) # no sql required...

animal_needs = [
]
session.add_all(animal_needs)

habitats = [
    Habitat(habitat_id=1, habitat_name="rugged mountains", temperature=78.5, humidity=45, light_level="High", interactive=False, location="East Zone"),
]
session.add_all(habitats)

diets = [
    Diet(diet_id=1, diet_group="Carnivore", food_items="Sheep meat"),
]
session.add_all(diets)

feeding_schedules = [
    FeedingSchedule(feeding_schedule_id=1, feeding_times="Every day at 9:00 AM and 4:00 PM"),
]
session.add_all(feeding_schedules)

employees = [
    Employee(employee_id=1, employee_name="Kyla", phone_number="302-555-0101", email="kyla@zooday.org", employee_type="CEO", employee_availability="Monday-Friday"),
]
session.add_all(employees)

employee_shifts = [
    EmployeeShift(shift_id=1, employee_id=1, habitat_id=1, date="12/05/2026", start_time="09:00", duration=8, present=True),
]
session.add_all(employee_shifts)

shift_swaps = [

]
session.add_all(shift_swaps)

# Commit to db
session.commit()
