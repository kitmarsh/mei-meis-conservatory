# Import necessary modules and models
from alchemyBase import Base, Habitat, Diet, FeedingSchedule, Employee, EmployeeShift, ShiftSwap, Animal, AnimalNeed
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker

# # To show the SQL that is running (optional)
# import logging
#
# #logging.basicConfig()
# #logging.getLogger("sqlalchemy.engine").setLevel(logging.INFO)

# This is our "connection" to the database
with open("pw.txt", "r") as f:
    password = f.read().strip()

# Create "engine" using connection string.
engine = create_engine(f'postgresql://neondb_owner:{password}@ep-tiny-wind-bdlre029.c-8.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require')

Session = sessionmaker(bind=engine)
session = Session()

# Basic command line main menu
def main_menu():
    while True:
        print("\n~~~ Zoo Day Database System ~~~")
        print("1. Search for an animal")
        print("2. Add a new animal")
        print("3. Update an animal's information")
        print("4. Exit")
        choice = input("Enter your choice (1-4): ")

        if choice == '1':
            search_animals()
        elif choice == '2':
            add_animal()
        elif choice == '3':
            update_animal_info()
        elif choice == '4':
            print("Exiting")
            break
        else:
            print("Invalid option. Try again.")

def search_animals():
    search_term = input("Enter an animal name or description (snow leopard): ").strip()
    search_pattern = f"%{search_term}%" # for similar matching

    animals = session.query(Animal).filter((Animal.name.ilike(search_pattern)) | (Animal.animal_desc.ilike(search_pattern))).all()

    if animals:
        for animal in animals:
            print(f"\nName: {animal.name}")
            print(f"Species: {animal.species}")
            print(f"Description: {animal.animal_desc}")
            print(f"Date of Birth: {animal.date_of_birth}")
            print(f"Weight: {animal.weight}")

            if animal.animal_needs:
                for need in animal.animal_needs:
                    print(f"Special Need: {need.need_desc}")
            else:
                print("Special Needs: None")
    else:
        print(f'No animals found matching "{search_term}".')

def add_animal():
    try:
        name = input("Enter the animal's name: ").strip()
        species = input("Enter the animal's species (Mammal, Reptile...): ").strip()
        animal_desc = input("Enter a description (Baby snow leopard...): ").strip()
        date_of_birth = input("Enter the date of birth (MM/DD/YYYY): ").strip()
        weight = float(input("Enter the animal's weight (lbs): ").strip())

        habitats = session.query(Habitat).order_by(Habitat.habitat_name).all()
        print("Available Habitats:")
        for habitat in habitats:
            print(f"{habitat.habitat_id}. {habitat.habitat_name}")

        habitat_id = int(input("Choose by habitat ID: ").strip())
        if not any(habitat.habitat_id == habitat_id for habitat in habitats):
            print("Invalid habitat ID.")
            return

        # Choose an existing diet or create a new one
        diets = session.query(Diet).order_by(Diet.diet_group).all()
        print("Available Diets:")
        for diet in diets:
            print(f"{diet.diet_id}. {diet.diet_group} ({diet.food_items})")
        diet_choice = int(input("Choose a diet ID, or enter 0 to create new diet: ").strip())

        if diet_choice == 0:
            diet_id = add_diet()
        else:
            if not any(diet.diet_id == diet_choice for diet in diets):
                print("Invalid diet ID.")
                return

            diet_id = diet_choice

        feeding_schedules = session.query(FeedingSchedule).order_by(FeedingSchedule.feeding_schedule_id).all()
        print("Available Feeding Schedules:")
        for feeding_schedule in feeding_schedules:
            print(f"{feeding_schedule.feeding_schedule_id}. {feeding_schedule.feeding_times}")

        feeding_schedule_id = int(input("Choose a feeding schedule ID: ").strip())
        if not any(feeding_schedule.feeding_schedule_id == feeding_schedule_id for feeding_schedule in feeding_schedules):
            print("Invalid feeding schedule ID.")
            return

        animal = Animal(
            name=name,
            species=species,
            animal_desc=animal_desc,
            date_of_birth=date_of_birth,
            weight=weight,
            habitat_id=habitat_id,
            diet_id=diet_id,
            feeding_schedule_id=feeding_schedule_id,
        )

        need_description = input("Enter any special needs for this animal, or type None: ").strip()
        if need_description and need_description.lower() != "none":
            care_instructions = input("Enter care instructions for this need: ").strip()

            animal_need = AnimalNeed(
                need_desc=need_description,
                care_instructions=care_instructions,
            )
            animal.animal_needs.append(animal_need)

        session.add(animal)
        session.commit()

        print(f"{animal.name} was added successfully with animal ID {animal.animal_id}.")

    except ValueError:
        session.rollback()
        print("Invalid number.")

    except Exception as error:
        session.rollback()
        print(f"Unable to add animal: {error}")

def add_diet():
    diet_group = input("Enter the diet group (Carnivore, Herbivore...): ").strip()
    food_items = input("Enter the food items: ").strip()

    new_diet = Diet(diet_group=diet_group, food_items=food_items)
    session.add(new_diet)
    session.flush()  # gets the new diet_id without committing yet

    return new_diet.diet_id

def update_animal_info():
    try:
        animal_id = int(input("Enter the animal's ID you'd like to make updates to: ").strip())
        animal = session.query(Animal).filter_by(animal_id=animal_id).first()
        if not animal:
            print("Animal not found.")
            return
        print(f"Updating Animal: {animal.name} ({animal.animal_desc})")
        field_to_update = input("What would you like to update (1, 2 or 3)?\n"
                                "1. Diet\n"
                                "2. Feeding Schedule\n"
                                "3. Special Needs\n").strip()

        if field_to_update == "1": # Diet update
            diets = session.query(Diet).order_by(Diet.diet_group).all()
            print("Available Diets:")
            for diet in diets:
                print(f"{diet.diet_id}. {diet.diet_group} ({diet.food_items})")

            diet_choice = int(input("Choose a diet ID, or enter 0 to create new diet: ").strip())
            if diet_choice == 0:
                animal.diet_id = add_diet()
            elif any(diet.diet_id == diet_choice for diet in diets):
                animal.diet_id = diet_choice
            else:
                print("Invalid diet ID.")
                return

        elif field_to_update == "2": # Feeding Schedule update
            feeding_schedules = session.query(FeedingSchedule).order_by(FeedingSchedule.feeding_schedule_id).all()
            print("Available Feeding Schedules:")
            for feeding_schedule in feeding_schedules:
                print(f"{feeding_schedule.feeding_schedule_id}. {feeding_schedule.feeding_times}")

            feeding_schedule_id = int(input("Choose a feeding schedule ID: ").strip())
            if not any(feeding_schedule.feeding_schedule_id == feeding_schedule_id for feeding_schedule in feeding_schedules):
                print("Invalid feeding schedule ID.")
                return

            animal.feeding_schedule_id = feeding_schedule_id

        elif field_to_update == "3": # Special Needs update
            print("Current Special Needs:")
            if animal.animal_needs:
                for need in animal.animal_needs:
                    print(f"ID: {need.need_id}. {need.need_desc} ({need.care_instructions})")
            else:
                print("None")

            need_action = input("1. Add a special need\n"
                                "2. Remove a special need\n").strip()

            if need_action == "1": # Add need
                need_description = input("Enter the special need: ").strip()
                care_instructions = input("Enter care instructions for this need: ").strip()
                animal.animal_needs.append(AnimalNeed(need_desc=need_description, care_instructions=care_instructions))

            elif need_action == "2": # Remove need
                need_id = int(input("Enter the ID of the need to remove: ").strip())
                need = next((need for need in animal.animal_needs if need.need_id == need_id), None)

                if not need:
                    print("That need does not belong to this animal.")
                    return
                session.delete(need)
            else:
                print("Invalid option.")
                return
        else:
            print("Invalid option.")
            return

        session.commit()
        print(f"{animal.name} was updated successfully.")

    except ValueError:
        session.rollback()
        print("Invalid number.")

    except Exception as error:
        session.rollback()
        print(f"Unable to update animal: {error}")

    # Run the main menu
if __name__ == "__main__":
    main_menu()
