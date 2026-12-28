import os
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

uri = os.getenv("MONGODB_URI")

if not uri:
    print("ERROR: MongoDB URI not found in .env")
else:
    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=10000)
        client.admin.command("ping")
        print("SUCCESS: MongoDB Connected!")
        print("Database:", os.getenv("DB_NAME"))
        client.close()
    except Exception as e:
        print("CONNECTION ERROR:", e)