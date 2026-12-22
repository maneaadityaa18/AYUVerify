import pymongo
from datetime import datetime, timezone
from .config import settings
from .security import hash_password

client = pymongo.MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=3000)
db = client[settings.DATABASE_NAME]

def setup_indexes():
    """Configures lookup and uniqueness indexes required by the API."""
    db["users"].create_index("email", unique=True)
    db["users"].create_index("participantId", unique=True)

    db["materials"].create_index("materialId", unique=True)
    db["materials"].create_index("materialName")

    db["identifications"].create_index("identificationId", unique=True)
    db["identifications"].create_index("userId")
    db["identifications"].create_index("createdAt")

    batches = db["batches"]
    duplicate_identification = next(
        batches.aggregate([
            {"$group": {"_id": "$identificationId", "count": {"$sum": 1}}},
            {"$match": {"count": {"$gt": 1}}},
            {"$limit": 1},
        ]),
        None,
    )
    if duplicate_identification:
        raise RuntimeError(
            "Cannot enforce one batch per identification: duplicate identificationId "
            f"{duplicate_identification['_id']} exists in MongoDB."
        )

    identification_indexes = [
        index for index in batches.list_indexes()
        if list(index["key"].items()) == [("identificationId", 1)]
    ]
    for index in identification_indexes:
        if not index.get("unique"):
            batches.drop_index(index["name"])
    if not any(index.get("unique") for index in identification_indexes):
        batches.create_index("identificationId", unique=True, name="identificationId_unique")
    batches.create_index("batchId", unique=True)
    batches.create_index("createdBy")
    batches.create_index("currentOwner")
    batches.create_index("journeyParticipants")
    batches.create_index("status")

    db["transfers"].create_index("transferId", unique=True)
    db["transfers"].create_index("batchId")
    db["transfers"].create_index("recipientId")
    db["transfers"].create_index("senderId")
    db["transfers"].create_index("status")

def repair_duplicate_participant_ids():
    """Repair legacy duplicate participant IDs before creating a unique index."""
    role_prefixes = {
        "COLLECTOR": "COL",
        "WHOLESALER": "WHO",
        "DISTRIBUTOR": "DIS",
        "MANUFACTURER": "MAN",
        "EXPERT": "EXP",
        "ADMIN": "ADM",
    }

    users = db["users"]
    participant_ids = {}
    repaired = 0

    for user in users.find({}, {"participantId": 1, "role": 1}).sort("_id", pymongo.ASCENDING):
        participant_id = user.get("participantId")
        if not participant_id:
            continue

        participant_ids.setdefault(participant_id, [])
        participant_ids[participant_id].append(user["_id"])

    for participant_id, duplicate_ids in participant_ids.items():
        if len(duplicate_ids) < 2:
            continue

        for duplicate_id in duplicate_ids[1:]:
            duplicate_user = users.find_one({"_id": duplicate_id})
            role = duplicate_user.get("role", "") if duplicate_user else ""
            prefix = role_prefixes.get(role, "PAR")
            count = users.count_documents({"role": role}) + 1
            new_participant_id = f"{prefix}-{count:04d}"

            while users.find_one({"participantId": new_participant_id}):
                count += 1
                new_participant_id = f"{prefix}-{count:04d}"

            users.update_one(
                {"_id": duplicate_id},
                {"$set": {"participantId": new_participant_id}},
            )
            repaired += 1

    if repaired:
        print(f"[Database Repair]: Reassigned {repaired} duplicate participant ID(s).")

def migrate_supply_chain_records():
    """Backfills custody aliases and recipient data for pre-workflow batches."""
    batches = db["batches"]
    transfers = db["transfers"]

    for batch in batches.find():
        participant_ids = [batch.get("createdBy"), batch.get("currentOwner")]
        batch_transfers = list(
            transfers.find({"batchId": batch.get("batchId")}).sort("createdAt", pymongo.ASCENDING)
        )
        for transfer in batch_transfers:
            sender = db["users"].find_one({"participantId": transfer.get("senderId")})
            recipient = db["users"].find_one({"participantId": transfer.get("recipientId")})
            if sender and not transfer.get("senderRole"):
                transfers.update_one(
                    {"_id": transfer["_id"]},
                    {"$set": {"senderRole": sender["role"]}},
                )
                transfer["senderRole"] = sender["role"]
            if recipient and not transfer.get("recipientRole"):
                transfers.update_one(
                    {"_id": transfer["_id"]},
                    {"$set": {"recipientRole": recipient["role"]}},
                )
                transfer["recipientRole"] = recipient["role"]
            participant_ids.extend([transfer.get("senderId"), transfer.get("recipientId")])

        updates = {
            "currentOwnerId": batch.get("currentOwner"),
            "journeyParticipants": [value for value in dict.fromkeys(participant_ids) if value],
        }
        pending = [
            transfer for transfer in batch_transfers
            if transfer.get("status") == "PENDING"
            and transfer.get("senderId") == batch.get("currentOwner")
            and transfer.get("recipientId") == batch.get("transferredTo")
        ]
        if batch.get("status") == "TRANSFER_PENDING" and not batch.get("pendingTransfer") and len(pending) == 1:
            transfer = pending[0]
            updates["pendingTransfer"] = {
                "transferId": transfer["transferId"],
                "senderId": transfer["senderId"],
                "recipientId": transfer["recipientId"],
                "recipientRole": transfer.get("recipientRole"),
                "createdAt": transfer.get("createdAt"),
            }

        batches.update_one(
            {"_id": batch["_id"]},
            {"$set": updates},
        )

def seed_database():
    """
    Seeds initial botanical knowledge records and default supply-chain test users
    into the database idempotently WITHOUT deleting existing or custom records.
    """
    repair_duplicate_participant_ids()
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

    migrate_supply_chain_records()
