import os
from pymongo import MongoClient
from datetime import datetime

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
client = MongoClient(MONGO_URI)
db = client.smart_safe

# Collections
users_col = db.users
access_log_col = db.access_log
enrolled_faces_col = db.enrolled_faces
unauthorized_faces_col = db.unauthorized_faces
humidity_log_col = db.humidity_log   # NEW

# Indexes
users_col.create_index("username", unique=True)
access_log_col.create_index("timestamp")
enrolled_faces_col.create_index("name")
unauthorized_faces_col.create_index("timestamp")
humidity_log_col.create_index("timestamp")   # NEW

# Insert default admin if not exists
if not users_col.find_one({"username": "admin"}):
    users_col.insert_one({
        "username": "admin",
        "password": "admin123",
        "role": "admin",
        "created_at": datetime.utcnow()
    })
    print("[DB] Created default admin user (admin/admin123)")

# Insert a normal user for testing
if not users_col.find_one({"username": "user1"}):
    users_col.insert_one({
        "username": "user1",
        "password": "pass123",
        "role": "user",
        "created_at": datetime.utcnow()
    })
    print("[DB] Created normal user (user1/pass123)")