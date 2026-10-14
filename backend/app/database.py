import pymongo
from datetime import datetime, timezone
from .config import settings
from .security import hash_password

client = pymongo.MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=3000)
db = client[settings.DATABASE_NAME]

def setup_indexes():
    """Configures performance and uniqueness indexes safely across collections."""
    try:
        # Users
        db["users"].create_index("email", unique=True)
        db["users"].create_index("participantId", unique=True)

        # Materials
        db["materials"].create_index("materialId", unique=True)
        db["materials"].create_index("materialName")

        # Identifications
        db["identifications"].create_index("identificationId", unique=True)
        db["identifications"].create_index("userId")
        db["identifications"].create_index("createdAt")

        # Batches
        db["batches"].create_index("batchId", unique=True)
        db["batches"].create_index("identificationId")
        db["batches"].create_index("createdBy")
        db["batches"].create_index("currentOwner")
        db["batches"].create_index("status")

        # Transfers
        db["transfers"].create_index("transferId", unique=True)
        db["transfers"].create_index("batchId")
        db["transfers"].create_index("recipientId")
        db["transfers"].create_index("senderId")
        db["transfers"].create_index("status")
    except Exception as e:
        print(f"[Database]: Index setup notice (offline or existing): {e}")

def seed_database():
    """
    Seeds initial botanical knowledge records and default supply-chain test users
    into the database idempotently WITHOUT deleting existing or custom records.
    """
    setup_indexes()
    materials_collection = db["materials"]

    # Non-destructive seeding: Never delete user-added or custom materials
    default_materials = [
        {
            "materialId": "MAT-001",
            "materialName": "Aloevera",
            "scientificName": "Aloe barbadensis miller",
            "materialType": "LEAF",
            "commonNames": ["Aloe Vera", "Ghritkumari"],
            "commonAdulterants": ["Water dilution", "Generic gel fillers"],
            "morphologicalFeatures": ["Thick fleshy green leaves", "Spiny margins", "Clear inner gel"],
            "description": "Fleshy leaf plant widely utilized for skincare, wound healing, and digestive health."
        },
        {
            "materialId": "MAT-002",
            "materialName": "Amla",
            "scientificName": "Phyllanthus emblica",
            "materialType": "FRUIT",
            "commonNames": ["Amla", "Indian Gooseberry", "Amalaki"],
            "commonAdulterants": ["Generic wild berries", "Waterlogged low-quality fruits"],
            "morphologicalFeatures": ["Round light greenish-yellow fruits", "6 vertical stripes", "Hard seed inside"],
            "description": "Rich source of Vitamin C, widely used in Ayurvedic formulations like Chyawanprash for rejuvenation."
        }
    ]

    for mat in default_materials:
        existing = materials_collection.find_one({"materialId": mat["materialId"]})
        if not existing:
            materials_collection.insert_one(mat)
            print(f"[Database Seeding]: Successfully seeded {mat['materialName']}.")
        else:
            materials_collection.replace_one({"materialId": mat["materialId"]}, mat)

    # Seed default role test users idempotently
    users_collection = db["users"]
    default_users = [
        {
            "participantId": "COL-0001",
            "name": "Ramesh Kumar",
            "email": "collector@ayurverify.com",
            "password": "Password123!",
            "role": "COLLECTOR",
            "organizationName": "Green Harvest Organics",
            "location": "Patan, Gujarat"
        },
        {
            "participantId": "WHO-0001",
            "name": "Suresh Patel",
            "email": "wholesaler@ayurverify.com",
            "password": "Password123!",
            "role": "WHOLESALER",
            "organizationName": "Apex Herbal Wholesalers",
            "location": "Ahmedabad, Gujarat"
        },
        {
            "participantId": "DIS-0001",
            "name": "Vikram Singh",
            "email": "distributor@ayurverify.com",
            "password": "Password123!",
            "role": "DISTRIBUTOR",
            "organizationName": "National Logistics & Supply",
            "location": "Mumbai, Maharashtra"
        },
        {
            "participantId": "MAN-0001",
            "name": "Ananya Sharma",
            "email": "manufacturer@ayurverify.com",
            "password": "Password123!",
            "role": "MANUFACTURER",
            "organizationName": "AyurPharma Industries",
            "location": "Haridwar, Uttarakhand"
        },
        {
            "participantId": "EXP-0001",
            "name": "Dr. V. K. Shastri",
            "email": "expert@ayurverify.com",
            "password": "Password123!",
            "role": "EXPERT",
            "organizationName": "Central Botanical Research Inst",
            "location": "New Delhi"
        },
        {
            "participantId": "ADM-0001",
            "name": "System Administrator",
            "email": "admin@ayurverify.com",
            "password": "Password123!",
            "role": "ADMIN",
            "organizationName": "AYUVerify Network Operations",
            "location": "Central Directorate"
        }
    ]

    for u in default_users:
        existing = users_collection.find_one({"email": u["email"]})
        if not existing:
            user_doc = {
                "participantId": u["participantId"],
                "name": u["name"],
                "email": u["email"],
                "hashedPassword": hash_password(u["password"]),
                "role": u["role"],
                "organizationName": u["organizationName"],
                "location": u["location"],
                "createdAt": datetime.now(timezone.utc).isoformat()
            }
            users_collection.insert_one(user_doc)
            print(f"[Database Seeding]: Created test user {u['email']} ({u['role']}).")
