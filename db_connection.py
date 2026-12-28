
import os
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")
DB_NAME = os.getenv("DB_NAME")

client = None
db = None

def connect_database():
    global client, db

    if not MONGODB_URI or not DB_NAME:
        raise ValueError("MongoDB settings are missing in .env")

    client = MongoClient(
        MONGODB_URI,
        serverSelectionTimeoutMS=10000
    )

    client.admin.command("ping")
    db = client[DB_NAME]

    return db
