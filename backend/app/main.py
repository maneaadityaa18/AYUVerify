import os
import time
import secrets
import math
from typing import List, Optional
from datetime import datetime, timezone
from contextlib import asynccontextmanager
import torch
from ultralytics import YOLO
from fastapi import FastAPI, Depends, HTTPException, status, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from bson.objectid import ObjectId
import pymongo
from pymongo.errors import DuplicateKeyError

from .config import settings
from .database import db, seed_database
from .security import hash_password, verify_password, create_access_token, decode_access_token
from .models import RoleEnum, UserRegister, UserLogin, UserResponse, TokenResponse, BatchCreate, BatchVerify, TransferAcceptance, TransferCreate, TransferReject, IssueReport, ExpertDecision

@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_database()
    yield
    # Shutdown logic if any

# Initialize FastAPI App
app = FastAPI(
    title="AyurVerify API Server",
    description="Secure supply-chain ledger and AI raw material verification backend.",
    version="1.0.0",
    lifespan=lifespan
)

# Secure CORS Middleware Configuration using configured origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Mount Static Files for Uploads
upload_dir_path = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "uploads"))
os.makedirs(upload_dir_path, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=upload_dir_path), name="uploads")


# Bearer token security scheme
security = HTTPBearer()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    """Dependency to retrieve the logged-in user from the JWT bearer token."""
    token = credentials.credentials
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired or is invalid. Please log in again."
        )

    email = payload["sub"]
    user = db["users"].find_one({"email": email})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account no longer exists."
        )

    # Convert MongoDB _id to string for model mapping
    user["id"] = str(user["_id"])
    return user

# ==========================================
# 0. Health Route
# ==========================================
@app.get("/health")
def get_health():
    try:
        db.command("ping")
        return {
            "status": "ok",
            "service": "AyurVerify API",
            "database": "connected",
        }
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "degraded",
                "service": "AyurVerify API",
                "database": "unavailable",
            },
        )


SUPPLY_CHAIN_NEXT_ROLE = {
    "COLLECTOR": "WHOLESALER",
    "WHOLESALER": "DISTRIBUTOR",
    "DISTRIBUTOR": "MANUFACTURER",
}


def _build_batch_event(
    event_type: str,
    actor: dict,
    occurred_at: str,
    detail: str,
    *,
    from_status: Optional[str],
    to_status: Optional[str],
    from_custodian: Optional[str],
    to_custodian: Optional[str],
    transfer_id: Optional[str] = None,
    intended_custodian: Optional[str] = None,
    location: Optional[str] = None,
) -> dict:
    event = {
        "eventId": secrets.token_hex(16).upper(),
        "type": event_type,
        "actor": actor["participantId"],
        "actorName": actor.get("name"),
        "actorRole": actor.get("role"),
        "actorOrganization": actor.get("organizationName"),
        "date": occurred_at,
        "location": location if location is not None else actor.get("location"),
        "fromStatus": from_status,
        "toStatus": to_status,
        "fromCustodian": from_custodian,
        "toCustodian": to_custodian,
        "detail": detail,
    }
    if transfer_id:
        event["transferId"] = transfer_id
    if intended_custodian:
        event["intendedCustodian"] = intended_custodian
    return event


def _allocate_batch_id() -> str:
    try:
        counter = db["counters"].find_one_and_update(
            {"_id": "batch_id_2026"},
            {"$inc": {"value": 1}},
            upsert=True,
            return_document=pymongo.ReturnDocument.AFTER,
        )
    except DuplicateKeyError:
        counter = db["counters"].find_one_and_update(
            {"_id": "batch_id_2026"},
            {"$inc": {"value": 1}},
            return_document=pymongo.ReturnDocument.AFTER,
        )
    batch_id = f"AYV-2026-{counter['value']:05d}"
    while db["batches"].find_one({"batchId": batch_id}):
        counter = db["counters"].find_one_and_update(
            {"_id": "batch_id_2026"},
            {"$inc": {"value": 1}},
            return_document=pymongo.ReturnDocument.AFTER,
        )
        batch_id = f"AYV-2026-{counter['value']:05d}"
    return batch_id


def _build_batch_passport(batch: dict) -> dict:
    material = db["materials"].find_one({"materialId": batch.get("materialId")})
    identification = db["identifications"].find_one(
        {"identificationId": batch.get("identificationId")}
    )
    creator = db["users"].find_one({"participantId": batch.get("createdBy")})
    owner = db["users"].find_one({"participantId": batch.get("currentOwner")})
    if identification:
        identification["_id"] = str(identification.get("_id", ""))

    transfers = list(
        db["transfers"].find({"batchId": batch["batchId"]}).sort("createdAt", pymongo.ASCENDING)
    )
    for transfer in transfers:
        transfer["_id"] = str(transfer.get("_id", ""))

    return {
        "batchId": batch["batchId"],
        "identificationId": batch.get("identificationId"),
        "materialId": batch.get("materialId"),
        "createdBy": batch.get("createdBy"),
        "createdByInfo": {
            "participantId": creator.get("participantId"),
            "name": creator.get("name"),
            "organizationName": creator.get("organizationName"),
            "location": creator.get("location"),
            "role": creator.get("role"),
        } if creator else None,
        "currentOwner": batch.get("currentOwner"),
        "currentOwnerId": batch.get("currentOwner"),
        "currentOwnerInfo": {
            "participantId": owner.get("participantId"),
            "name": owner.get("name"),
            "organizationName": owner.get("organizationName"),
            "role": owner.get("role"),
            "location": owner.get("location"),
        } if owner else None,
        "status": batch.get("status"),
        "verificationStatus": batch.get("verificationStatus", "Pending"),
        "riskLevel": batch.get("riskLevel", "LOW"),
        "transferredTo": batch.get("transferredTo"),
        "transferredToName": batch.get("transferredToName"),
        "createdAt": batch.get("createdAt"),
        "sourceLocation": batch.get("sourceLocation"),
        "notes": batch.get("notes", ""),
        "history": batch.get("history", []),
        "transferHistory": transfers,
        "verificationRecords": batch.get("verificationRecords", []),
        "reportedIssue": batch.get("reportedIssue"),
        "expertReviewRequired": batch.get("expertReviewRequired", False),
        "expertReviewReasons": batch.get("expertReviewReasons", []),
        "expertReviewStatus": batch.get("expertReviewStatus"),
        "material": {
            "materialId": material.get("materialId"),
            "materialName": material.get("materialName"),
            "scientificName": material.get("scientificName"),
        } if material else None,
        "identification": identification,
    }


def _can_access_batch(batch: dict, current_user: dict) -> bool:
    if current_user.get("role") == "ADMIN":
        return True
    participants = set(batch.get("journeyParticipants", []))
    participants.update([batch.get("createdBy"), batch.get("currentOwner")])
    pending = batch.get("pendingTransfer") or {}
    if pending.get("recipientId"):
        participants.add(pending["recipientId"])
    return current_user.get("participantId") in participants

# ==========================================
# 1. Authentication Routes
# ==========================================
@app.post("/api/v1/auth/register", response_model=UserResponse)
def register_user(req: UserRegister):
    users_collection = db["users"]

    # Prevent unauthorized administrator self-registration
    if req.role == RoleEnum.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ADMIN_REGISTRATION_RESTRICTED", "message": "Administrator accounts cannot be created via public registration."}
        )

    # Check email uniqueness
    if users_collection.find_one({"email": req.email}):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "EMAIL_ALREADY_REGISTERED", "message": "An account with this email already exists."}
        )

    # Generate Unique Participant ID (e.g. COL-0001, WHO-0002) with collision prevention
    role_prefixes = {
        "COLLECTOR": "COL",
        "WHOLESALER": "WHO",
        "DISTRIBUTOR": "DIS",
        "MANUFACTURER": "MAN",
        "EXPERT": "EXP",
        "ADMIN": "ADM"
    }
    prefix = role_prefixes.get(req.role, "PAR")
    count = users_collection.count_documents({"role": req.role}) + 1
    participant_id = f"{prefix}-{count:04d}"
    while users_collection.find_one({"participantId": participant_id}):
        count += 1
        participant_id = f"{prefix}-{count:04d}"

    # Create user document
    user_doc = {
        "participantId": participant_id,
        "name": req.name,
        "email": req.email,
        "hashedPassword": hash_password(req.password),
        "role": req.role,
        "organizationName": req.organizationName,
        "location": req.location,
        "createdAt": datetime.now(timezone.utc).isoformat()
    }

    users_collection.insert_one(user_doc)
    return UserResponse(
        participantId=participant_id,
        name=req.name,
        email=req.email,
        role=req.role,
        organizationName=req.organizationName,
        location=req.location
    )

@app.post("/api/v1/auth/login", response_model=TokenResponse)
def login_user(req: UserLogin):
    users_collection = db["users"]
    user = users_collection.find_one({"email": req.email})

    if not user or not verify_password(req.password, user["hashedPassword"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_CREDENTIALS", "message": "Incorrect email or password."}
        )

    access_token = create_access_token(data={"sub": user["email"]})

    user_res = UserResponse(
        participantId=user["participantId"],
        name=user["name"],
        email=user["email"],
        role=user["role"],
        organizationName=user["organizationName"],
        location=user["location"]
    )

    return TokenResponse(
        accessToken=access_token,
        tokenType="bearer",
        user=user_res
    )

@app.get("/api/v1/auth/me", response_model=UserResponse)
def get_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(
        participantId=current_user["participantId"],
        name=current_user["name"],
        email=current_user["email"],
        role=current_user["role"],
        organizationName=current_user["organizationName"],
        location=current_user["location"]
    )

# ==========================================
# 2. Materials (Botanical Knowledge Base)
# ==========================================
@app.get("/api/v1/materials")
def get_materials(current_user: dict = Depends(get_current_user)):
    materials = list(db["materials"].find({}))
    for m in materials:
        m["_id"] = str(m["_id"])
    return materials

@app.get("/api/v1/materials/{materialId}")
def get_material(materialId: str, current_user: dict = Depends(get_current_user)):
    m = db["materials"].find_one({"materialId": materialId})
    if not m:
        raise HTTPException(status_code=404, detail="Material classification not found.")
    m["_id"] = str(m["_id"])
    return m

# ==========================================
# 3. AI Prediction Pipeline & History
# ==========================================
# Lazy-loaded YOLOv8n detector model helper
_yolo_model = None

def get_yolo_model():
    global _yolo_model
    if _yolo_model is None:
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        # Allow environment override first if provided
        candidate_weights = []
        if settings.YOLO_WEIGHTS_PATH:
            candidate_weights.append(os.path.abspath(settings.YOLO_WEIGHTS_PATH))
            candidate_weights.append(os.path.join(project_root, settings.YOLO_WEIGHTS_PATH))

        candidate_weights.extend([
            os.path.join(project_root, "runs", "ayurverify_class01_exp2", "weights", "best.pt"),
            os.path.join(project_root, "runs", "ayurverify_yolov8n", "weights", "best.pt"),
            os.path.join(project_root, "runs", "mpbd18_smoke_test", "weights", "best.pt"),
            os.path.join(project_root, "runs", "detect_smoke_test", "weights", "best.pt"),
            os.path.join(project_root, "yolov8n.pt"),
        ])
        weights_path = next((path for path in candidate_weights if os.path.exists(path)), "yolov8n.pt")
        _yolo_model = YOLO(weights_path)
    return _yolo_model

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

@app.post("/api/v1/predictions")
async def predict_crop(image: UploadFile = File(...), current_user: dict = Depends(get_current_user)):
    # Validate MIME type
    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Only raw image file uploads (JPEG, PNG, WebP) are supported.")

    # Validate extension whitelist
    file_ext = os.path.splitext(image.filename or "")[1].lower()
    if file_ext not in ALLOWED_IMAGE_EXTENSIONS:
        # Fallback to .jpg if content-type is jpeg
        if image.content_type in ["image/jpeg", "image/jpg"]:
            file_ext = ".jpg"
        elif image.content_type == "image/png":
            file_ext = ".png"
        elif image.content_type == "image/webp":
            file_ext = ".webp"
        else:
            raise HTTPException(status_code=400, detail="Unsupported image format. Allowed extensions: .jpg, .jpeg, .png, .webp")

    # Read image contents with size limit
    content = await image.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(content) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Image file exceeds maximum permitted size of {settings.MAX_UPLOAD_SIZE_MB} MB."
        )

    # Safe collision-free prediction ID setup
    identification_id = f"ID-2026-{secrets.token_hex(3).upper()}"

    # Save image file to uploads folder
    upload_dir_path = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "uploads"))
    os.makedirs(upload_dir_path, exist_ok=True)

    safe_filename = f"{identification_id}{file_ext}"
    dest_path = os.path.join(upload_dir_path, safe_filename)

    try:
        with open(dest_path, "wb") as f:
            f.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded image: {str(e)}")

    # Read image to get dimensions and validate image integrity
    try:
        import cv2
    except ImportError as exc:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(
            status_code=500,
            detail="OpenCV is not installed. Install backend requirements and restart the API server."
        ) from exc

    img = cv2.imread(dest_path)
    if img is None:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(status_code=400, detail="Uploaded file is corrupt or not a readable image format.")

    img_h, img_w = img.shape[:2]

    # Run YOLOv8n inference
    device = "cuda" if torch.cuda.is_available() else "cpu"
    try:
        model = get_yolo_model()
        start_time = time.time()
        results = model(dest_path, device=device, verbose=False)
        inference_time_ms = (time.time() - start_time) * 1000
    except Exception as e:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(status_code=500, detail=f"Model inference failed: {str(e)}")

    # Parse YOLO boxes with dynamic fallback class map
    detections = []
    class_names = {0: "Aloevera", 1: "Amla"}
    model_names = model.names if hasattr(model, 'names') and model.names else {}

    if results and len(results[0].boxes) > 0:
        for box in results[0].boxes:
            cls_id = int(box.cls[0].item())
            conf = float(box.conf[0].item())
            material_name = model_names.get(cls_id, class_names.get(cls_id, f"Material_{cls_id}"))
            xyxy = box.xyxy[0].tolist()
            x1, y1, x2, y2 = map(int, xyxy)

            # Map class name (skip other classes for prototype)
            if cls_id in class_names:
                detections.append({
                    "class_id": cls_id,
                    "class_name": class_names[cls_id],
                    "confidence": round(conf, 4),
                    "bbox": {
                        "x1": x1,
                        "y1": y1,
                        "x2": x2,
                        "y2": y2
                    },
                    "normalized_bbox": {
                        "x1": round(x1 / img_w, 4),
                        "y1": round(y1 / img_h, 4),
                        "x2": round(x2 / img_w, 4),
                        "y2": round(y2 / img_h, 4)
                    }
                })

    # Sort detections by confidence descending
    detections = sorted(detections, key=lambda x: x["confidence"], reverse=True)

    # Handle "no detections": clean up temporary image to prevent storage leak
    if not detections:
        if os.path.exists(dest_path):
            try:
                os.remove(dest_path)
            except OSError:
                pass
        response = {
            "success": True,
            "detections": [],
            "message": "No supported medicinal material detected.",
            "inference_time_ms": round(inference_time_ms, 2),
            "device": device
        }
        return response

    # Primary detection details
    primary_det = detections[0]
    class_name = primary_det["class_name"]
    best_confidence = primary_det["confidence"]

    # Look up matching material in MongoDB
    material_rec = db["materials"].find_one({"materialName": {"$regex": f"^{class_name}$", "$options": "i"}})

    prediction_result = {
        "success": True,
        "detections": detections,
        "inference_time_ms": round(inference_time_ms, 2),
        "device": device,
        "identificationId": identification_id,
        "userId": current_user.get("participantId", "SYSTEM"),
        "imageUrl": f"/uploads/{safe_filename}",
        "material": {
            "id": material_rec["materialId"] if material_rec else "MAT-001",
            "name": material_rec["materialName"] if material_rec else class_name,
            "scientificName": material_rec["scientificName"] if material_rec else "Aloe barbadensis miller"
        },
        "confidence": best_confidence,
        "riskLevel": "LOW" if best_confidence > 0.7 else "MEDIUM",
        "status": "AI_IDENTIFIED",
        "imageQuality": "GOOD",
        "createdAt": datetime.now(timezone.utc).isoformat()
    }

    # Save identification record with failure cleanup
    try:
        db["identifications"].insert_one(prediction_result.copy())
    except Exception as e:
        if os.path.exists(dest_path):
            try:
                os.remove(dest_path)
            except OSError:
                pass
        raise HTTPException(status_code=500, detail="Database persistence failed for identification record.")

    # Map _id object to string
    prediction_result["_id"] = str(prediction_result.get("_id", ""))
    return prediction_result

@app.get("/api/v1/predictions/history")
def get_prediction_history(current_user: dict = Depends(get_current_user), limit: int = 50):
    """Retrieves previous crop identification records scoped to the authenticated user."""
    participant_id = current_user.get("participantId")
    query = {"userId": participant_id} if current_user.get("role") != "ADMIN" else {}

    records = list(
        db["identifications"]
        .find(query)
        .sort("createdAt", pymongo.DESCENDING)
        .limit(max(1, min(limit, 100)))
    )
    for r in records:
        r["_id"] = str(r["_id"])
    return records


# ==========================================
# 4. Batches Routes
# ==========================================
@app.post("/api/v1/batches")
def create_batch(req: BatchCreate, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "COLLECTOR":
        raise HTTPException(status_code=403, detail="Only Collector participants can register new batches.")

    ident = db["identifications"].find_one({"identificationId": req.identificationId})
    if not ident:
        raise HTTPException(status_code=404, detail="Crop identification record not found.")
    if ident.get("userId") != current_user["participantId"]:
        raise HTTPException(status_code=403, detail="You can only create a batch from your own identification.")

    material = db["materials"].find_one({"materialId": req.materialId})
    if not material:
        raise HTTPException(status_code=404, detail="Selected botanical material was not found.")

    prediction = ident.get("material") or {}
    confidence = ident.get("confidence")
    prediction_material_id = prediction.get("id")
    detections = ident.get("detections") or []
    review_reasons = []
    try:
        confidence_score = float(confidence)
        confidence_is_valid = math.isfinite(confidence_score) and 0 <= confidence_score <= 1
    except (TypeError, ValueError):
        confidence_score = None
        confidence_is_valid = False
    if not confidence_is_valid or confidence_score < 0.7:
        review_reasons.append("LOW_CONFIDENCE")
    if not prediction_material_id or prediction_material_id != req.materialId:
        review_reasons.append("UNSUPPORTED_OR_MISMATCHED_CLASS")
    if not detections:
        review_reasons.append("NO_SUPPORTED_DETECTION")
    if ident.get("riskLevel", "LOW") != "LOW":
        review_reasons.append("PREDICTION_RISK_REQUIRES_REVIEW")

    requires_expert_review = bool(review_reasons)
    batch_id = _allocate_batch_id()

    now_str = datetime.now(timezone.utc).isoformat()
    initial_status = "PENDING_EXPERT_REVIEW" if requires_expert_review else "READY_FOR_TRANSFER"
    initial_history = [
        _build_batch_event(
            "BATCH_CREATED",
            current_user,
            now_str,
            f"Batch initialized at {req.sourceLocation} by Collector {current_user['name']} ({current_user['organizationName']}).",
            from_status=None,
            to_status=initial_status,
            from_custodian=None,
            to_custodian=current_user["participantId"],
            location=req.sourceLocation,
        )
    ]
    initial_verification = [
        {
            "verifiedBy": current_user["participantId"],
            "actorName": current_user["name"],
            "actorRole": current_user["role"],
            "organizationName": current_user["organizationName"],
            "date": now_str,
            "location": req.sourceLocation,
            "verificationType": "AI_IDENTIFICATION",
            "decision": "IDENTIFIED",
            "remarks": f"Batch registered from identification {req.identificationId}.",
            "comments": f"Batch registered from identification {req.identificationId}.",
        }
    ]
    if requires_expert_review:
        initial_history.append(
            _build_batch_event(
                "EXPERT_REVIEW_REQUIRED",
                current_user,
                now_str,
                f"Expert review required before transfer: {', '.join(review_reasons)}.",
                from_status=initial_status,
                to_status=initial_status,
                from_custodian=current_user["participantId"],
                to_custodian=current_user["participantId"],
                location=req.sourceLocation,
            )
        )

    batch_doc = {
        "batchId": batch_id,
        "identificationId": req.identificationId,
        "materialId": req.materialId,
        "createdBy": current_user["participantId"],
        "currentOwner": current_user["participantId"],
        "currentOwnerId": current_user["participantId"],
        "journeyParticipants": [current_user["participantId"]],
        "status": initial_status,
        "verificationStatus": "Pending Expert Review" if requires_expert_review else "Pending Wholesaler Verification",
        "expertReviewRequired": requires_expert_review,
        "expertReviewResumeStatus": "READY_FOR_TRANSFER",
        "expertReviewResumeVerificationStatus": "Pending Wholesaler Verification",
        "expertReviewReasons": review_reasons,
        "pendingTransfer": None,
        "riskLevel": ident.get("riskLevel", "LOW"),
        "createdAt": now_str,
        "sourceLocation": req.sourceLocation,
        "notes": req.notes or "",
        "history": initial_history,
        "verificationRecords": initial_verification,
        "transferHistory": [],
        "reportedIssue": {
            "reason": "AI identification requires expert review",
            "description": f"Expert review reasons: {', '.join(review_reasons)}.",
            "reportedBy": current_user["participantId"],
            "reportedByName": current_user["name"],
            "reportedByRole": current_user["role"],
            "createdAt": now_str,
        } if requires_expert_review else None,
    }
    batch_doc.pop("pendingTransfer")

    try:
        db["batches"].insert_one(batch_doc)
    except pymongo.errors.DuplicateKeyError as exc:
        raise HTTPException(
            status_code=409,
            detail="A batch already exists for this crop identification or the batch ID was concurrently allocated.",
        ) from exc
    batch_doc["_id"] = str(batch_doc["_id"])
    return batch_doc

@app.get("/api/v1/batches")
def get_user_batches(current_user: dict = Depends(get_current_user)):
    participant_id = current_user["participantId"]
    query = {} if current_user.get("role") == "ADMIN" else {
        "$or": [
            {"currentOwner": participant_id},
            {"createdBy": participant_id},
            {"journeyParticipants": participant_id},
        ]
    }
    batches = list(db["batches"].find(query).sort("createdAt", pymongo.DESCENDING))

    for b in batches:
        b["_id"] = str(b["_id"])
        mat = db["materials"].find_one({"materialId": b["materialId"]})
        if mat:
            b["material"] = mat["materialName"]
            b["scientificName"] = mat["scientificName"]
        else:
            b["material"] = b.get("material", "Unknown Material")
            b["scientificName"] = b.get("scientificName", "Unknown Taxonomy")

        owner_user = db["users"].find_one({"participantId": b["currentOwner"]})
        if owner_user:
            b["currentOwnerName"] = f"{owner_user['organizationName']} ({b['currentOwner']})"
        else:
            b["currentOwnerName"] = b["currentOwner"]
        b["currentOwnerId"] = b.get("currentOwner")

    return batches

@app.get("/api/v1/batches/{batchId}")
def get_batch_passport(batchId: str, current_user: dict = Depends(get_current_user)):
    batch = db["batches"].find_one({"batchId": batchId})
    if not batch:
        raise HTTPException(status_code=404, detail="Material batch passport not found.")
    if not _can_access_batch(batch, current_user):
        raise HTTPException(status_code=403, detail="You are not part of this batch's supply-chain journey.")
    return _build_batch_passport(batch)

@app.post("/api/v1/batches/{batchId}/verify")
def verify_received_batch(batchId: str, req: BatchVerify, current_user: dict = Depends(get_current_user)):
    batch = db["batches"].find_one({"batchId": batchId})
    if not batch:
        raise HTTPException(status_code=404, detail="Batch passport not found.")

    if batch["currentOwner"] != current_user["participantId"]:
        raise HTTPException(status_code=403, detail="You can only verify batches currently under your custody.")
    if current_user["role"] == "COLLECTOR" or batch.get("status") not in ["VERIFIED", "TRANSFER_ACCEPTED"]:
        raise HTTPException(
            status_code=409,
            detail="Physical receipt verification is recorded when the intended recipient accepts a transfer.",
        )
    is_legacy_acceptance = batch.get("status") == "TRANSFER_ACCEPTED"
    if is_legacy_acceptance:
        if not (req.visualIntegrity and req.weightMatch and req.sealCheck):
            raise HTTPException(status_code=422, detail="Failed physical checks must be rejected.")
        if len((req.comments or "").strip()) < 5:
            raise HTTPException(status_code=422, detail="Verification remarks must contain at least 5 characters.")

    now_str = datetime.now(timezone.utc).isoformat()
    verification_record = {
        "verifiedBy": current_user["participantId"],
        "actorName": current_user["name"],
        "actorRole": current_user["role"],
        "organizationName": current_user["organizationName"],
        "date": now_str,
        "location": current_user["location"],
        "verificationType": "SUPPLEMENTAL_PHYSICAL_CHECK",
        "decision": "VERIFIED",
        "checks": {
            "visualIntegrity": req.visualIntegrity,
            "weightMatch": req.weightMatch,
            "sealCheck": req.sealCheck
        },
        "remarks": req.comments or "",
        "comments": req.comments or ""
    }

    next_status = (
        "COMPLETED" if is_legacy_acceptance and current_user["role"] == "MANUFACTURER"
        else "VERIFIED"
    )
    verification_event = _build_batch_event(
        "BATCH_VERIFIED",
        current_user,
        now_str,
        f"Physical packaging inspected by {current_user['name']} ({current_user['role']} at {current_user['organizationName']}). Checks - Visual: {'PASS' if req.visualIntegrity else 'FAIL'}, Weight: {'PASS' if req.weightMatch else 'FAIL'}, Seals: {'PASS' if req.sealCheck else 'FAIL'}. Comments: {req.comments or 'None'}.",
        from_status=batch["status"],
        to_status=next_status,
        from_custodian=current_user["participantId"],
        to_custodian=current_user["participantId"],
        location=current_user["location"],
    )
    if is_legacy_acceptance:
        verification_record["verificationType"] = "LEGACY_TRANSFER_ACCEPTANCE"
        verification_status = f"Verified by {current_user['role'].title()}"
        if next_status == "COMPLETED":
            verification_status = "Verified by Manufacturer — Supply Chain Completed"
    else:
        verification_status = batch.get("verificationStatus", "Verified")
    update_fields = {"status": next_status, "verificationStatus": verification_status} if is_legacy_acceptance else {}
    updated = db["batches"].update_one(
        {
            "batchId": batchId,
            "currentOwner": current_user["participantId"],
            "status": batch["status"],
        },
        {
            "$set": update_fields,
            "$push": {
                "history": verification_event,
                "verificationRecords": verification_record
            }
        }
    )
    if updated.modified_count != 1:
        raise HTTPException(status_code=409, detail="Batch state changed before verification could be recorded.")
    return {"message": "Physical verification successfully logged.", "status": next_status}

# ==========================================
# 5. Participant Directory & Search
# ==========================================
@app.get("/api/v1/participants/search")
def search_participants(q: Optional[str] = "", role: Optional[str] = "", current_user: dict = Depends(get_current_user)):
    users_collection = db["users"]
    query_filter = {}
    if role:
        query_filter["role"] = role
    if q and q.strip():
        query_filter["$or"] = [
            {"participantId": {"$regex": q.strip(), "$options": "i"}},
            {"organizationName": {"$regex": q.strip(), "$options": "i"}},
            {"name": {"$regex": q.strip(), "$options": "i"}}
        ]

    results = users_collection.find(query_filter).limit(20)
    safe_results = []
    for user in results:
        # Exclude self from recipient list
        if user["participantId"] != current_user["participantId"]:
            safe_results.append({
                "participantId": user["participantId"],
                "name": user["name"],
                "organizationName": user["organizationName"],
                "role": user["role"],
                "location": user["location"]
            })
    return safe_results

# ==========================================
# 6. Supply-Chain Handoff Transfers
# ==========================================
@app.post("/api/v1/batches/{batchId}/transfer")
def transfer_batch_ownership(batchId: str, req: TransferCreate, current_user: dict = Depends(get_current_user)):
    batch = db["batches"].find_one({"batchId": batchId})
    if not batch:
        raise HTTPException(status_code=404, detail="Batch passport not found.")

    # Verify ownership
    if batch["currentOwner"] != current_user["participantId"]:
        raise HTTPException(status_code=403, detail={"code": "BATCH_NOT_OWNED", "message": "You do not own this batch."})

    if batch["status"] not in ["READY_FOR_TRANSFER", "VERIFIED"]:
        raise HTTPException(
            status_code=400,
            detail={"code": "BATCH_NOT_TRANSFERABLE", "message": f"Batch status is {batch['status']}. Only ready/verified batches can be transferred."}
        )
    if batch.get("expertReviewRequired"):
        raise HTTPException(status_code=409, detail="Expert approval is required before this batch can be transferred.")

    recipient = db["users"].find_one({"participantId": req.recipientId})
    if not recipient:
        raise HTTPException(status_code=404, detail={"code": "RECIPIENT_NOT_FOUND", "message": "The selected recipient participant does not exist."})

    owner = db["users"].find_one({"participantId": batch["currentOwner"]})
    if not owner or owner.get("role") != current_user["role"]:
        raise HTTPException(status_code=409, detail="Batch custodian role does not match the authenticated participant.")

    expected_next_role = SUPPLY_CHAIN_NEXT_ROLE.get(owner["role"])
    if not expected_next_role:
        raise HTTPException(status_code=400, detail={"code": "TRANSFER_NOT_ALLOWED", "message": "This role cannot initiate a supply-chain transfer."})
    if recipient["role"] != expected_next_role:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "WRONG_NEXT_ROLE",
                "message": f"Supply-chain order requires transfer to the next role ({expected_next_role}). You selected {recipient['role']} ({req.recipientId})."
            }
        )

    rand_suffix = secrets.token_hex(8).upper()
    transfer_id = f"TRF-2026-{rand_suffix}"
    while db["transfers"].find_one({"transferId": transfer_id}):
        rand_suffix = secrets.token_hex(8).upper()
        transfer_id = f"TRF-2026-{rand_suffix}"
    now_str = datetime.now(timezone.utc).isoformat()

    transfer_doc = {
        "transferId": transfer_id,
        "batchId": batchId,
        "senderId": current_user["participantId"],
        "senderRole": current_user["role"],
        "recipientId": req.recipientId,
        "recipientRole": recipient["role"],
        "note": req.note or "",
        "status": "PENDING",
        "createdAt": now_str,
        "updatedAt": now_str,
    }

    timeline_event = _build_batch_event(
        "TRANSFER_REQUESTED",
        current_user,
        now_str,
        f"Transfer initiated to {recipient['organizationName']} ({req.recipientId}). Note: {req.note or 'None'}.",
        from_status=batch["status"],
        to_status="TRANSFER_PENDING",
        from_custodian=current_user["participantId"],
        to_custodian=current_user["participantId"],
        transfer_id=transfer_id,
        intended_custodian=req.recipientId,
        location=current_user["location"],
    )

    db["transfers"].insert_one(transfer_doc)
    reserved_batch = db["batches"].find_one_and_update(
        {
            "batchId": batchId,
            "currentOwner": current_user["participantId"],
            "status": {"$in": ["READY_FOR_TRANSFER", "VERIFIED"]},
            "pendingTransfer": {"$exists": False},
            "expertReviewRequired": {"$ne": True},
        },
        {
            "$set": {
                "status": "TRANSFER_PENDING",
                "transferredTo": req.recipientId,
                "transferredToName": recipient["organizationName"],
                "pendingTransfer": {
                    "transferId": transfer_id,
                    "senderId": current_user["participantId"],
                    "recipientId": req.recipientId,
                    "recipientRole": recipient["role"],
                    "createdAt": now_str,
                },
            },
            "$addToSet": {"journeyParticipants": {"$each": [current_user["participantId"], req.recipientId]}},
            "$push": {
                "history": timeline_event,
                "transferHistory": {
                    "transferId": transfer_id,
                    "senderId": current_user["participantId"],
                    "senderRole": current_user["role"],
                    "recipientId": req.recipientId,
                    "recipientRole": recipient["role"],
                    "status": "PENDING",
                    "createdAt": now_str,
                    "remarks": req.note or "",
                },
            },
        },
        return_document=pymongo.ReturnDocument.AFTER,
    )
    if not reserved_batch:
        db["transfers"].delete_one({"transferId": transfer_id, "status": "PENDING"})
        raise HTTPException(status_code=409, detail="Batch state changed or another transfer request is already pending.")

    return {"message": "Handoff transfer request successfully dispatched.", "transferId": transfer_id}

@app.get("/api/v1/transfers/incoming")
def get_incoming_transfers(current_user: dict = Depends(get_current_user)):
    transfers = list(db["transfers"].find(
        {"recipientId": current_user["participantId"], "status": "PENDING"}
    ).sort("createdAt", pymongo.ASCENDING))

    detailed_requests = []
    for t in transfers:
        batch = db["batches"].find_one({"batchId": t["batchId"]})
        if not batch:
            continue
        pending = batch.get("pendingTransfer") or {}
        if (
            batch.get("status") != "TRANSFER_PENDING"
            or pending.get("transferId") != t["transferId"]
            or pending.get("recipientId") != current_user["participantId"]
        ):
            continue
        sender = db["users"].find_one({"participantId": t["senderId"]})
        passport = _build_batch_passport(batch)
        identification = passport["identification"] or {}
        detailed_requests.append({
            "transferId": t["transferId"],
            "batchId": t["batchId"],
            "material": (passport.get("material") or {}).get("materialName", "Unknown Material"),
            "materialId": batch.get("materialId"),
            "scientificName": (passport.get("material") or {}).get("scientificName", "Unknown Taxonomy"),
            "fromId": t["senderId"],
            "fromOrg": sender.get("organizationName", "Unknown Organization") if sender else "Unknown Organization",
            "fromName": sender.get("name", "Unknown User") if sender else "Unknown User",
            "fromRole": t.get("senderRole", sender.get("role") if sender else "Unknown Role"),
            "toId": t["recipientId"],
            "toRole": t.get("recipientRole"),
            "confidence": identification.get("confidence"),
            "riskLevel": batch.get("riskLevel", "LOW"),
            "date": t["createdAt"],
            "note": t.get("note", ""),
            "sourceLocation": batch.get("sourceLocation"),
            "collectorInfo": passport.get("createdByInfo"),
            "identification": identification,
            "verificationRecords": passport.get("verificationRecords", []),
            "history": passport.get("history", []),
        })
    return detailed_requests

@app.post("/api/v1/transfers/{transferId}/accept")
def accept_handoff_transfer(
    transferId: str,
    req: TransferAcceptance,
    current_user: dict = Depends(get_current_user),
):
    transfer = db["transfers"].find_one({"transferId": transferId})
    if not transfer:
        raise HTTPException(status_code=404, detail="Handoff request transaction not found.")

    if transfer["status"] != "PENDING":
        raise HTTPException(status_code=400, detail={"code": "TRANSFER_ALREADY_ACCEPTED", "message": "This transfer is no longer pending."})

    if transfer["recipientId"] != current_user["participantId"]:
        raise HTTPException(status_code=403, detail="You do not have permission to accept this handoff.")
    if not (req.visualIntegrity and req.weightMatch and req.sealCheck):
        raise HTTPException(status_code=422, detail="Failed physical checks must be submitted as a rejection.")

    batch = db["batches"].find_one({"batchId": transfer["batchId"]})
    if not batch:
        raise HTTPException(status_code=404, detail="Batch passport not found.")
    if (
        batch.get("status") != "TRANSFER_PENDING"
        or batch.get("currentOwner") != transfer["senderId"]
        or (batch.get("pendingTransfer") or {}).get("transferId") != transferId
    ):
        raise HTTPException(status_code=409, detail="Transfer is no longer the active pending handoff for this batch.")
    if transfer.get("recipientRole") != current_user["role"]:
        raise HTTPException(status_code=403, detail="The authenticated participant role does not match the transfer recipient role.")

    sender = db["users"].find_one({"participantId": transfer["senderId"]})
    if not sender or sender.get("role") != transfer.get("senderRole"):
        raise HTTPException(status_code=409, detail="Transfer sender identity or role is no longer valid.")
    if SUPPLY_CHAIN_NEXT_ROLE.get(sender["role"]) != current_user["role"]:
        raise HTTPException(status_code=409, detail="Transfer does not follow the required supply-chain sequence.")

    now_str = datetime.now(timezone.utc).isoformat()
    next_status = "COMPLETED" if current_user["role"] == "MANUFACTURER" else "VERIFIED"
    timeline_event = _build_batch_event(
        "TRANSFER_ACCEPTED",
        current_user,
        now_str,
        f"Handoff accepted by {current_user['organizationName']} ({current_user['participantId']}). Physical checks passed. Remarks: {req.remarks}",
        from_status="TRANSFER_PENDING",
        to_status=next_status,
        from_custodian=transfer["senderId"],
        to_custodian=current_user["participantId"],
        transfer_id=transferId,
        location=current_user["location"],
    )
    verification_record = {
        "verifiedBy": current_user["participantId"],
        "actorName": current_user["name"],
        "actorRole": current_user["role"],
        "organizationName": current_user["organizationName"],
        "date": now_str,
        "location": current_user["location"],
        "verificationType": "TRANSFER_ACCEPTANCE",
        "decision": "ACCEPTED",
        "remarks": req.remarks,
        "comments": req.remarks,
        "transferId": transferId,
        "checks": {
            "visualIntegrity": req.visualIntegrity,
            "weightMatch": req.weightMatch,
            "sealCheck": req.sealCheck,
        },
    }
    is_final_handoff = current_user["role"] == "MANUFACTURER"
    verification_status = f"Verified by {current_user['role'].title()}"
    if is_final_handoff:
        verification_status = "Verified by Manufacturer — Supply Chain Completed"

    accepted_batch = db["batches"].find_one_and_update(
        {
            "batchId": transfer["batchId"],
            "status": "TRANSFER_PENDING",
            "currentOwner": transfer["senderId"],
            "pendingTransfer.transferId": transferId,
            "pendingTransfer.recipientId": current_user["participantId"],
        },
        {
            "$set": {
                "currentOwner": current_user["participantId"],
                "currentOwnerId": current_user["participantId"],
                "status": next_status,
                "verificationStatus": verification_status,
                "lastAcceptedTransferId": transferId,
            },
            "$unset": {"transferredTo": 1, "transferredToName": 1, "pendingTransfer": 1},
            "$addToSet": {"journeyParticipants": current_user["participantId"]},
            "$push": {
                "history": timeline_event,
                "verificationRecords": verification_record,
                "transferHistory": {
                    "transferId": transferId,
                    "senderId": transfer["senderId"],
                    "senderRole": transfer["senderRole"],
                    "recipientId": current_user["participantId"],
                    "recipientRole": current_user["role"],
                    "status": "ACCEPTED",
                    "createdAt": transfer["createdAt"],
                    "completedAt": now_str,
                    "remarks": req.remarks,
                },
            },
        },
        return_document=pymongo.ReturnDocument.AFTER,
    )
    if not accepted_batch:
        raise HTTPException(status_code=409, detail="Batch state changed before acceptance; refresh and try again.")

    transfer_update = db["transfers"].update_one(
        {"transferId": transferId, "status": "PENDING"},
        {
            "$set": {
                "status": "ACCEPTED",
                "decision": "ACCEPTED",
                "acceptedAt": now_str,
                "completedAt": now_str,
                "updatedAt": now_str,
                "remarks": req.remarks,
                "checks": verification_record["checks"],
            }
        },
    )
    if transfer_update.modified_count != 1:
        raise HTTPException(status_code=409, detail="Batch acceptance was recorded, but the transfer record could not be synchronized.")
    return {
        "message": "Physical verification accepted and custody transferred.",
        "status": next_status,
        "currentOwnerId": current_user["participantId"],
        "verificationStatus": verification_status,
    }

@app.post("/api/v1/transfers/{transferId}/reject")
def reject_handoff_transfer(transferId: str, req: TransferReject, current_user: dict = Depends(get_current_user)):
    transfer = db["transfers"].find_one({"transferId": transferId})
    if not transfer:
        raise HTTPException(status_code=404, detail="Handoff request transaction not found.")

    if transfer["status"] != "PENDING":
        raise HTTPException(status_code=400, detail="This transfer is no longer pending.")

    if transfer["recipientId"] != current_user["participantId"]:
        raise HTTPException(status_code=403, detail="You do not have permission to reject this handoff.")
    if transfer.get("recipientRole") != current_user["role"]:
        raise HTTPException(status_code=403, detail="The authenticated participant role does not match the transfer recipient role.")
    batch = db["batches"].find_one({"batchId": transfer["batchId"]})
    if not batch or (
        batch.get("status") != "TRANSFER_PENDING"
        or batch.get("currentOwner") != transfer["senderId"]
        or (batch.get("pendingTransfer") or {}).get("transferId") != transferId
    ):
        raise HTTPException(status_code=409, detail="Transfer is no longer the active pending handoff for this batch.")

    now_str = datetime.now(timezone.utc).isoformat()
    timeline_event = _build_batch_event(
        "TRANSFER_REJECTED",
        current_user,
        now_str,
        f"Handoff rejected by {current_user['organizationName']} ({current_user['participantId']}). Reason: {req.reason}",
        from_status="TRANSFER_PENDING",
        to_status="REJECTED",
        from_custodian=transfer["senderId"],
        to_custodian=transfer["senderId"],
        transfer_id=transferId,
        intended_custodian=current_user["participantId"],
        location=current_user["location"],
    )
    rejection_record = {
        "verifiedBy": current_user["participantId"],
        "actorName": current_user["name"],
        "actorRole": current_user["role"],
        "organizationName": current_user["organizationName"],
        "date": now_str,
        "location": current_user["location"],
        "verificationType": "TRANSFER_ACCEPTANCE",
        "decision": "REJECTED",
        "remarks": req.reason,
        "comments": req.reason,
        "transferId": transferId,
    }
    rejected_batch = db["batches"].find_one_and_update(
        {
            "batchId": transfer["batchId"],
            "status": "TRANSFER_PENDING",
            "currentOwner": transfer["senderId"],
            "pendingTransfer.transferId": transferId,
            "pendingTransfer.recipientId": current_user["participantId"],
        },
        {
            "$set": {
                "status": "REJECTED",
                "verificationStatus": f"Rejected by {current_user['role'].title()}",
                "rejectionReason": req.reason,
            },
            "$unset": {"transferredTo": 1, "transferredToName": 1, "pendingTransfer": 1},
            "$push": {
                "history": timeline_event,
                "verificationRecords": rejection_record,
                "transferHistory": {
                    "transferId": transferId,
                    "senderId": transfer["senderId"],
                    "senderRole": transfer["senderRole"],
                    "recipientId": current_user["participantId"],
                    "recipientRole": current_user["role"],
                    "status": "REJECTED",
                    "createdAt": transfer["createdAt"],
                    "completedAt": now_str,
                    "remarks": req.reason,
                },
            },
        },
        return_document=pymongo.ReturnDocument.AFTER,
    )
    if not rejected_batch:
        raise HTTPException(status_code=409, detail="Batch state changed before rejection; refresh and try again.")

    transfer_update = db["transfers"].update_one(
        {"transferId": transferId, "status": "PENDING"},
        {
            "$set": {
                "status": "REJECTED",
                "decision": "REJECTED",
                "rejectedAt": now_str,
                "completedAt": now_str,
                "updatedAt": now_str,
                "rejectionReason": req.reason,
                "remarks": req.reason,
            }
        },
    )
    if transfer_update.modified_count != 1:
        raise HTTPException(status_code=409, detail="Batch rejection was recorded, but the transfer record could not be synchronized.")
    return {"message": "Handoff rejected. Batch journey terminated.", "status": "REJECTED"}

# ==========================================
# 7. QR / Public Batch Lookup
# ==========================================
@app.get("/api/v1/public/batches/{batchId}")
def get_public_batch_passport(batchId: str):
    batch = db["batches"].find_one({"batchId": batchId})
    if not batch:
        raise HTTPException(status_code=404, detail="Requested batch ID not found on public index ledger.")

    # Fetch safe metadata details only (Section 85.3)
    mat = db["materials"].find_one({"materialId": batch["materialId"]})

    # Filter timeline events to only show public safe participant information
    public_timeline = []
    for step in batch["history"]:
        public_timeline.append({
            "action": step["type"].replace("_", " ").title(),
            "id": step["actor"],
            "date": step["date"].split("T")[0]
        })

    return {
        "batchId": batch["batchId"],
        "materialName": mat["materialName"] if mat else "Unknown Material",
        "scientificName": mat["scientificName"] if mat else "Unknown",
        "riskLevel": batch["riskLevel"],
        "status": batch["status"],
        "currentOwnerId": batch["currentOwner"],
        "timeline": public_timeline
    }

# ==========================================
# 8. Dashboard APIs
# ==========================================
@app.get("/api/v1/dashboard/summary")
def get_dashboard_summary(current_user: dict = Depends(get_current_user)):
    participant_id = current_user["participantId"]

    if current_user["role"] == "COLLECTOR":
        total_identifications = db["identifications"].count_documents({"userId": participant_id})
        total_batches = db["batches"].count_documents({"createdBy": participant_id})

        # Transfers sent that are pending
        pending_transfers = db["transfers"].count_documents({
            "senderId": participant_id,
            "status": "PENDING"
        })

        # Transfers rejected
        rejected_transfers = db["transfers"].count_documents({
            "senderId": participant_id,
            "status": "REJECTED"
        })

        return {
            "totalIdentifications": total_identifications,
            "totalBatches": total_batches,
            "pendingTransfers": pending_transfers,
            "rejectedTransfers": rejected_transfers
        }
    elif current_user["role"] == "EXPERT":
        pending_reviews = db["batches"].count_documents({"status": "PENDING_EXPERT_REVIEW"})
        return {
            "pendingReviews": pending_reviews
        }
    else:
        # Wholesaler / Distributor / Manufacturer
        incoming_transfers = db["transfers"].count_documents({
            "recipientId": participant_id,
            "status": "PENDING"
        })

        received_batches = db["batches"].count_documents({"currentOwner": participant_id})

        pending_verification = db["batches"].count_documents({
            "currentOwner": participant_id,
            "status": "TRANSFER_ACCEPTED" # Handoff finished, pending check
        })

        outgoing_transfers = db["transfers"].count_documents({
            "senderId": participant_id,
            "status": "PENDING"
        })

        return {
            "incomingTransfers": incoming_transfers,
            "receivedBatches": received_batches,
            "pendingVerification": pending_verification,
            "outgoingTransfers": outgoing_transfers
        }

# ==========================================
# 9. Expert Botanical Review APIs
# ==========================================
@app.post("/api/v1/batches/{batchId}/report-issue")
def report_batch_issue(batchId: str, req: IssueReport, current_user: dict = Depends(get_current_user)):
    batch = db["batches"].find_one({"batchId": batchId})
    if not batch:
        raise HTTPException(status_code=404, detail="Batch passport not found.")

    now_str = datetime.now(timezone.utc).isoformat()

    if current_user["role"] not in ["WHOLESALER", "DISTRIBUTOR", "MANUFACTURER"]:
        raise HTTPException(status_code=403, detail="Only downstream supply-chain custodians can report identification issues.")
    if batch.get("currentOwner") != current_user["participantId"]:
        raise HTTPException(status_code=403, detail="Only the current custodian can report an identification issue.")
    if batch.get("status") not in ["READY_FOR_TRANSFER", "VERIFIED"]:
        raise HTTPException(status_code=409, detail="This batch cannot be escalated from its current lifecycle state.")

    timeline_event = _build_batch_event(
        "ISSUE_REPORTED",
        current_user,
        now_str,
        f"Identification issue reported by {current_user['name']} ({current_user['role']}). Reason: {req.reason}. Description: {req.description}.",
        from_status=batch["status"],
        to_status="PENDING_EXPERT_REVIEW",
        from_custodian=current_user["participantId"],
        to_custodian=current_user["participantId"],
        location=current_user["location"],
    )
    issue_record = {
        "verifiedBy": current_user["participantId"],
        "actorName": current_user["name"],
        "actorRole": current_user["role"],
        "organizationName": current_user["organizationName"],
        "date": now_str,
        "verificationType": "EXPERT_REVIEW_ESCALATION",
        "decision": "NEEDS_REVIEW",
        "remarks": req.description,
        "comments": req.description,
    }
    updated = db["batches"].update_one(
        {
            "batchId": batchId,
            "currentOwner": current_user["participantId"],
            "status": batch["status"],
        },
        {
            "$set": {
                "status": "PENDING_EXPERT_REVIEW",
                "verificationStatus": "Pending Expert Review",
                "expertReviewRequired": True,
                "expertReviewResumeStatus": batch["status"],
                "expertReviewResumeVerificationStatus": batch.get("verificationStatus", "Pending Wholesaler Verification"),
                "reportedIssue": {
                    "reason": req.reason,
                    "description": req.description,
                    "reportedBy": current_user["participantId"],
                    "reportedByName": current_user["name"],
                    "reportedByRole": current_user["role"],
                    "createdAt": now_str
                }
            },
            "$push": {
                "history": timeline_event,
                "verificationRecords": issue_record,
            }
        }
    )
    if updated.modified_count != 1:
        raise HTTPException(status_code=409, detail="Batch state changed before it could be escalated.")
    return {"message": "Batch flagged for expert review.", "status": "PENDING_EXPERT_REVIEW"}

@app.get("/api/v1/expert/reviews")
def get_expert_reviews(current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["EXPERT", "ADMIN"]:
        raise HTTPException(status_code=403, detail="Access denied. Expert role required.")

    batches = list(db["batches"].find({"status": "PENDING_EXPERT_REVIEW"}).sort("createdAt", pymongo.ASCENDING))
    detailed_reviews = []
    for b in batches:
        passport = _build_batch_passport(b)
        detailed_reviews.append({
            "batchId": b["batchId"],
            "materialName": (passport.get("material") or {}).get("materialName", "Unknown Material"),
            "scientificName": (passport.get("material") or {}).get("scientificName", "Unknown"),
            "status": b["status"],
            "reportedIssue": b.get("reportedIssue"),
            "identification": passport.get("identification"),
            "expertReviewReasons": b.get("expertReviewReasons", []),
            "createdByInfo": passport.get("createdByInfo"),
            "currentOwnerInfo": passport.get("currentOwnerInfo"),
            "sourceLocation": b.get("sourceLocation"),
            "verificationRecords": b.get("verificationRecords", []),
            "createdAt": b["createdAt"],
        })
    return detailed_reviews

@app.get("/api/v1/expert/reviews/{batchId}")
def get_expert_review_detail(batchId: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["EXPERT", "ADMIN"]:
        raise HTTPException(status_code=403, detail="Access denied. Expert role required.")

    batch = db["batches"].find_one({"batchId": batchId, "status": "PENDING_EXPERT_REVIEW"})
    if not batch:
        raise HTTPException(status_code=404, detail="Pending expert review case not found.")
    return _build_batch_passport(batch)

@app.post("/api/v1/expert/reviews/{batchId}/decision")
def submit_expert_decision(batchId: str, req: ExpertDecision, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "EXPERT":
        raise HTTPException(status_code=403, detail="Only an Expert can submit a botanical review decision.")

    batch = db["batches"].find_one({"batchId": batchId, "status": "PENDING_EXPERT_REVIEW"})
    if not batch:
        raise HTTPException(status_code=404, detail="Pending expert review case not found.")

    now_str = datetime.now(timezone.utc).isoformat()

    if req.decision == "APPROVE":
        next_status = batch.get("expertReviewResumeStatus", "READY_FOR_TRANSFER")
        timeline_event = _build_batch_event(
            "EXPERT_VERIFIED",
            current_user,
            now_str,
            f"Botanical identification issue reviewed and APPROVED by Expert {current_user['name']}. Notes: {req.notes}.",
            from_status="PENDING_EXPERT_REVIEW",
            to_status=next_status,
            from_custodian=batch.get("currentOwner"),
            to_custodian=batch.get("currentOwner"),
            location=current_user["location"],
        )
    else:
        next_status = "REJECTED"
        timeline_event = _build_batch_event(
            "EXPERT_REJECTED",
            current_user,
            now_str,
            f"Botanical identification issue reviewed and REJECTED by Expert {current_user['name']}. Reason: {req.notes}.",
            from_status="PENDING_EXPERT_REVIEW",
            to_status=next_status,
            from_custodian=batch.get("currentOwner"),
            to_custodian=batch.get("currentOwner"),
            location=current_user["location"],
        )

    verification_record = {
        "verifiedBy": current_user["participantId"],
        "actorName": current_user["name"],
        "actorRole": current_user["role"],
        "organizationName": current_user["organizationName"],
        "date": now_str,
        "location": current_user["location"],
        "verificationType": "EXPERT_BOTANICAL_REVIEW",
        "decision": req.decision,
        "remarks": req.notes,
        "comments": req.notes,
    }
    update_fields = {
        "status": next_status,
        "verificationStatus": (
            batch.get("expertReviewResumeVerificationStatus", "Pending Wholesaler Verification")
            if req.decision == "APPROVE"
            else "Rejected by Expert"
        ),
        "expertReviewRequired": False,
        "expertReviewStatus": req.decision,
        "expertReviewCompletedAt": now_str,
    }
    updated = db["batches"].update_one(
        {"batchId": batchId, "status": "PENDING_EXPERT_REVIEW"},
        {
            "$set": update_fields,
            "$push": {
                "history": timeline_event,
                "verificationRecords": verification_record,
            },
        }
    )
    if updated.modified_count != 1:
        raise HTTPException(status_code=409, detail="Review was already completed or the batch state changed.")
    return {"message": f"Expert review decision ({req.decision}) recorded successfully.", "status": next_status}

# ==========================================
# 10. Administrator APIs
# ==========================================
@app.get("/api/v1/admin/summary")
def get_admin_summary(current_user: dict = Depends(get_current_user)):
    """Provides empirical system metrics to the administrator workspace."""
    if current_user["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Access denied. Administrator privileges required.")

    total_users = db["users"].count_documents({})
    total_batches = db["batches"].count_documents({})
    total_inferences = db["identifications"].count_documents({})
    pending_reviews = db["batches"].count_documents({"status": "PENDING_EXPERT_REVIEW"})
    total_transfers = db["transfers"].count_documents({})

    return {
        "registeredParticipants": total_users,
        "activeBatches": total_batches,
        "totalInferences": total_inferences,
        "pendingReviews": pending_reviews,
        "totalTransfers": total_transfers,
        "systemHealth": "OPERATIONAL"
    }

@app.get("/api/v1/admin/users")
def get_admin_users(current_user: dict = Depends(get_current_user)):
    """Lists registered network participants for administrator audit."""
    if current_user["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Access denied. Administrator privileges required.")

    users = list(db["users"].find({}, {"hashedPassword": 0}).limit(100))
    for u in users:
        u["_id"] = str(u["_id"])
    return users
