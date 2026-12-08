from sqlalchemy import create_engine

# import our models from the other file
from alchemyBase import Base

# to show the sql that is running
import logging

logging.basicConfig()
logging.getLogger("sqlalchemy.engine").setLevel(logging.INFO)

with open("pw.txt", "r") as f:
    password = f.read().strip()

# Create "engine" using connection string. Notice the addition of psycopg at start of string. 
# otherwise it will default to psycopg2 (which you can also install but it's not necessary)
engine = create_engine(f'postgresql://neondb_owner:{password}@ep-wandering-dust-bd5i971w.c-8.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require')
#engine = create_engine('sqlite:///airlineAlchemyExample.db')

# this will actually construct the tables from the objects
Base.metadata.create_all(engine)
