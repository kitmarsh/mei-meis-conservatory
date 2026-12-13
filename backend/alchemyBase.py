"""Provides base classes for zoo db"""

from sqlalchemy import Column, String, Integer, ForeignKey, Boolean, DECIMAL
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

# Create a base class for declarative class definitions
# this keeps track of all the subclasses created from it. So it basically represents our schema.
Base = declarative_base()


class Habitat(Base):
    """this represents a single table in the database. Notice - no SQL! Wow!"""
    __tablename__ = "Habitats"

    habitat_id = Column(Integer, primary_key=True)
    habitat_name = Column(String)
    temperature = Column(DECIMAL)
    humidity = Column(DECIMAL)
    light_level = Column(String)
    interactive = Column(Boolean)
    location = Column(String)

    # This is an odd thing. Relationships have nothing to do with DDL,
    # but rather are about relationships between classes (in the application)
    # The relationships can be defined "both ways"
    # it's kind of like a "reverse foreign key."
    # this allows me to easily filter for all of a habitat's animals, for example
    # by accessing the "animals" attribute of this class
    animals = relationship("Animal", back_populates="habitat")

    employee_shifts = relationship(
        "EmployeeShift",
        back_populates="habitat",
    )

class Diet(Base):
    """Diets table"""
    __tablename__ = "Diets"

    diet_id = Column(Integer, primary_key=True)
    diet_group = Column(String)
    food_items = Column(String)

    # Again, same "reverse" foreign key relationship
    animals = relationship("Animal", back_populates="diet")

class FeedingSchedule(Base):
    """Feeding schedules"""
    __tablename__ = "Feeding Schedules"

    feeding_schedule_id = Column(Integer, primary_key=True)
    feeding_times = Column(String)

    # Again, same "reverse" foreign key relationship
    animal = relationship(
        "Animal",
        back_populates="feeding_schedule"
    )

class Employee(Base):
    """Employees"""
    __tablename__ = "Employees"

    employee_id = Column(Integer, primary_key=True)
    employee_name = Column(String)
    phone_number = Column(String)
    email = Column(String)
    employee_type = Column(String)
    employee_availability = Column(String)
    login_username = Column(String)
    login_password = Column(String)

    # Again, same "reverse" foreign key relationship
    employee_shifts = relationship(
        "EmployeeShift",
        back_populates="employee",
    )

class EmployeeShift(Base):
    """Employee shifts"""
    __tablename__ = "Employee Shifts"

    shift_id = Column(Integer, primary_key=True)

    # now this defines columns that are foreign keys.
    # in this case, the employee and habitat for the shift
    employee_id = Column(
        Integer,
        ForeignKey("Employees.employee_id"),
    )
    habitat_id = Column(
        Integer,
        ForeignKey("Habitats.habitat_id"),
    )

    date = Column(String)
    start_time = Column(String)
    duration = Column(Integer)
    present = Column(Boolean)

    # Normal relationships, the same "info" as the employee_id and habitat_id foreign keys
    # but it's defining the relationship between the classes
    employee = relationship(
        "Employee",
        back_populates="employee_shifts",
    )
    habitat = relationship(
        "Habitat",
        back_populates="employee_shifts",
    )

    # same "reverse" foreign key for the shift swaps table
    offered_swaps = relationship(
        "ShiftSwap",
        foreign_keys="ShiftSwap.offered_shift_id",
        back_populates="offered_shift",
    )
    requested_swaps = relationship(
        "ShiftSwap",
        foreign_keys="ShiftSwap.requested_shift_id",
        back_populates="requested_shift",
    )

class Animal(Base):
    """Animals"""
    __tablename__ = "Animals"

    animal_id = Column(Integer, primary_key=True)

    # now this defines columns that are foreign keys.
    # in this case, the habitat, diet, and feeding schedule for the animal
    habitat_id = Column(
        Integer,
        ForeignKey("Habitats.habitat_id"),
    )
    diet_id = Column(
        Integer,
        ForeignKey("Diets.diet_id"),
    )
    feeding_schedule_id = Column(
        Integer,
        ForeignKey("Feeding Schedules.feeding_schedule_id")
    )

    species = Column(String)
    name = Column(String)
    date_of_birth = Column(String)
    animal_desc = Column(String)
    weight = Column(DECIMAL)
    image_filename = Column(String)

    # Normal relationships, the same "info" as the foreign keys
    # but it's defining the relationship between the classes
    habitat = relationship(
        "Habitat",
        back_populates="animals",
    )
    diet = relationship(
        "Diet",
        back_populates="animals",
    )
    feeding_schedule = relationship(
        "FeedingSchedule",
        back_populates="animal",
    )

    # same "reverse" foreign key for the animal needs table
    animal_needs = relationship(
        "AnimalNeed",
        back_populates="animal",
    )

class AnimalNeed(Base):
    """Animal needs"""
    __tablename__ = "Animal Needs"

    need_id = Column(Integer, primary_key=True)
    animal_id = Column(
        Integer,
        ForeignKey("Animals.animal_id"),
    )
    need_desc = Column(String)
    care_instructions = Column(String)

    # Relationships
    animal = relationship(
        "Animal",
        back_populates="animal_needs",
    )

class ShiftSwap(Base):
    """Shift swaps"""
    __tablename__ = "Shift Swaps"

    swap_id = Column(Integer, primary_key=True)
    offered_shift_id = Column(
        Integer,
        ForeignKey("Employee Shifts.shift_id"),
    )
    requested_shift_id = Column(
        Integer,
        ForeignKey("Employee Shifts.shift_id"),
    )
    request_status = Column(String)

    # Relationships
    offered_shift = relationship(
        "EmployeeShift",
        foreign_keys=[offered_shift_id],
        back_populates="offered_swaps",
    )
    requested_shift = relationship(
        "EmployeeShift",
        foreign_keys=[requested_shift_id],
        back_populates="requested_swaps",
    )

    requester_id = Column(Integer, ForeignKey("Employees.employee_id"))
    recipient_id = Column(Integer, ForeignKey("Employees.employee_id"))