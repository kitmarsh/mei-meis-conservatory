"""Full system to interact with zoo database."""
# Import necessary modules and models
from alchemyBase import Base, Habitat, Diet, FeedingSchedule, Employee, EmployeeShift, ShiftSwap, Animal, AnimalNeed
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Used to strip non-letter characters when generating an email from a name
import re

# This is our "connection" to the database
with open("pw.txt", "r") as f:
    password = f.read().strip()

# Create "engine" using connection string.
engine = create_engine(f'postgresql://neondb_owner:{password}@ep-tiny-wind-bdlre029.c-8.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require', pool_pre_ping=True)

Session = sessionmaker(bind=engine)
session = Session()

# Top level menu. Routes to the employee and animal sub-menus.
def main_menu():
    while True:
        print("\n~~~ Zoo Day Database System ~~~")
        print("1. Employees")
        print("2. Animals")
        print("3. Exit")
        choice = input("Enter your choice (1-3): ")

        if choice == '1':
            employee_menu()
        elif choice == '2':
            animal_menu()
        elif choice == '3':
            print("Exiting")
            break
        else:
            print("Invalid option. Try again.")


# ~~~~~~~~~~~~~~~~~~~~~~~~~~~~ EMPLOYEES ~~~~~~~~~~~~~~~~~~~~~~~~~~~~

# Employee sub-menu
def employee_menu():
    while True:
        print("\n~~~ Employees ~~~")
        print("1. Search for an employee")
        print("2. Add a new employee")
        print("3. View and update an employee's information")
        print("4. Back to main menu")
        choice = input("Enter your choice (1-4): ")

        if choice == '1':
            search_employees()
        elif choice == '2':
            add_employee()
        elif choice == '3':
            update_employee_info()
        elif choice == '4':
            break
        else:
            print("Invalid option. Try again.")

def generate_email(employee_name):
    """Build the company email from a name, stripping all non-letter characters.

    For example, "Kyla O'Brien" becomes kyla@mmconservatory.org.
    """
    local_part = re.sub(r"[^a-zA-Z]", "", employee_name).lower()
    return local_part[:4] + "@mmconservatory.org"

def search_employees():
    """Search for employees by name or type and print their full information."""
    try:
        search_term = input("Enter an employee name or type (Kyla, CEO...): ").strip()
        search_pattern = f"%{search_term}%" # for similar matching

        employees = session.query(Employee).filter((Employee.employee_name.ilike(search_pattern)) | (Employee.employee_type.ilike(search_pattern))).all()

        if employees:
            for employee in employees:
                print(f"\nEmployee ID: {employee.employee_id}")
                print(f"Name: {employee.employee_name}")
                print(f"Type: {employee.employee_type}")
                print(f"Phone Number: {employee.phone_number}")
                print(f"Email: {employee.email}")
                print(f"Availability: {employee.employee_availability}")
        else:
            print(f'No employees found matching "{search_term}".')
    finally:
        # Close the read transaction so the session does not sit idle while
        # waiting for the next menu input (avoids the Neon idle-in-transaction timeout)
        session.rollback()

def add_employee():
    """Add a new employee to the database, including login credentials for the web app."""
    try:
        first_name = input("Enter the employee's first name: ").strip()
        last_name = input("Enter the employee's last name: ").strip()
        employee_name = f"{first_name} {last_name}"
        employee_type = input("Enter the employee's type (CEO, Manager, Zookeeper...): ").strip()
        phone_number = input("Enter the employee's phone number: ").strip()
        employee_availability = input("Enter the employee's availability (Monday-Friday...): ").strip()

        # Auto-generate the company email from the name (e.g. "Kyla Smith" -> kyla@mmconservatory.org)
        email = generate_email(employee_name)

        # Login credentials used by the frontend web app sign in
        login_username = input("Enter a login username for this employee: ").strip()
        login_password = input("Enter a login password for this employee: ").strip()

        employee = Employee(
            employee_name=employee_name,
            employee_type=employee_type,
            phone_number=phone_number,
            email=email,
            employee_availability=employee_availability,
            login_username=login_username,
            login_password=login_password,
        )

        session.add(employee)
        session.commit()

        print(f"{employee.employee_name} was added successfully with employee ID {employee.employee_id}.")

    except Exception as error:
        session.rollback()
        print(f"Unable to add employee: {error}")

def update_employee_info():
    """View a single employee's information and update the chosen field."""
    try:
        employee_id = int(input("Enter the employee's ID you'd like to make updates to: ").strip())
        employee = session.query(Employee).filter_by(employee_id=employee_id).first()
        if not employee:
            print("Employee not found.")
            return
        print(f"Updating Employee: {employee.employee_name} ({employee.employee_type})")
        field_to_update = input("What would you like to update (1-5)?\n"
                                "1. Name\n"
                                "2. Type\n"
                                "3. Phone Number\n"
                                "4. Availability\n"
                                "5. Login Credentials\n").strip()

        if field_to_update == "1": # Name update (also regenerates the derived email)
            first_name = input("Enter the new first name: ").strip()
            last_name = input("Enter the new last name: ").strip()
            employee.employee_name = f"{first_name} {last_name}"
            employee.email = generate_email(employee.employee_name)

        elif field_to_update == "2": # Type update
            employee.employee_type = input("Enter the new type (CEO, Manager, Zookeeper...): ").strip()

        elif field_to_update == "3": # Phone number update
            employee.phone_number = input("Enter the new phone number: ").strip()

        elif field_to_update == "4": # Availability update
            employee.employee_availability = input("Enter the new availability (Monday-Friday...): ").strip()

        elif field_to_update == "5": # Login credentials update
            employee.login_username = input("Enter the new login username: ").strip()
            employee.login_password = input("Enter the new login password: ").strip()

        else:
            print("Invalid option.")
            return

        session.commit()
        print(f"{employee.employee_name} was updated successfully.")

    except ValueError:
        session.rollback()
        print("Invalid number.")

    except Exception as error:
        session.rollback()
        print(f"Unable to update employee: {error}")


# ~~~~~~~~~~~~~~~~~~~~~~~~~~~~ ANIMALS ~~~~~~~~~~~~~~~~~~~~~~~~~~~~

# Animal sub-menu
def animal_menu():
    """Menu for animal configuration."""
    while True:
        print("\n~~~ Animals ~~~")
        print("1. Search for an animal")
        print("2. Add a new animal")
        print("3. Update an animal's information")
        print("4. Back to main menu")
        choice = input("Enter your choice (1-4): ")

        if choice == '1':
            search_animals()
        elif choice == '2':
            add_animal()
        elif choice == '3':
            update_animal_info()
        elif choice == '4':
            break
        else:
            print("Invalid option. Try again.")

def search_animals():
    """View an animal's information"""
    try:
        search_term = input("Enter an animal name or description (snow leopard): ").strip()
        search_pattern = f"%{search_term}%" # for similar matching

        animals = session.query(Animal).filter((Animal.name.ilike(search_pattern)) | (Animal.animal_desc.ilike(search_pattern))).all()

        if animals:
            for animal in animals:
                print(f"\nName: {animal.name}")
                print(f"Animal ID: {animal.animal_id}")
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
    finally:
        # Close the read transaction so the session does not sit idle while
        # waiting for the next menu input (avoids the Neon idle-in-transaction timeout)
        session.rollback()

def add_animal():
    """Add a new animal to the zoo, the animal could have a new diet and/or feeding schedule as well."""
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

def update_animal_info():
    """Update an animal's diet, feeding schedule, or special needs."""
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

            feeding_schedule_choice = int(input("Choose a feeding_schedule_id, or enter 0 to create new schedule: ").strip())
            if feeding_schedule_choice == 0:
                animal.feeding_schedule_id = add_feeding_schedule()
            elif any(feeding_schedule.feeding_schedule_id == feeding_schedule_choice for feeding_schedule in feeding_schedules):
                animal.feeding_schedule_id = feeding_schedule_choice
            else:
                print("Invalid feeding schedule ID.")
                return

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
# Animal Helpers
def add_diet():
    """Helper method to add a new diet to Diets table"""
    diet_group = input("Enter the diet group (Carnivore, Herbivore...): ").strip()
    food_items = input("Enter the food items: ").strip()

    new_diet = Diet(diet_group=diet_group, food_items=food_items)
    session.add(new_diet)
    session.flush()  # gets the new diet_id without committing yet

    return new_diet.diet_id

def add_feeding_schedule():
    """Helper method to add a new feeding schedule to FeedingSchedule table"""
    input_feeding_schedule = input("Enter the feeding schedule (Tuesdays and Thursdays, Three times daily...): ").strip()

    new_feeding_schedule = FeedingSchedule(feeding_times=input_feeding_schedule)
    session.add(new_feeding_schedule)
    session.flush()

    return new_feeding_schedule.feeding_schedule_id

# Run the main menu
if __name__ == "__main__":
    main_menu()
