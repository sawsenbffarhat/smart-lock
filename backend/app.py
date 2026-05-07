"""
Smart Safe – Flask Backend (MongoDB, embedding-only, role-based, humidity logging)
Compatible with ESP32 using HiveMQ Cloud TLS and topics:
 - safe/lock/command   (lock_on = close, lock_off = open)
 - safe/lock/status    (Locked / Unlocked)
 - safe/sensor/humidity
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import jwt
import datetime
import base64
import os
import threading
import time
import io
import numpy as np
from PIL import Image
from bson import ObjectId
import json
from functools import wraps

# MQTT
try:
    import paho.mqtt.client as mqtt
    import ssl
    MQTT_AVAILABLE = True
except ImportError:
    MQTT_AVAILABLE = False

# MongoDB
from db import users_col, access_log_col, enrolled_faces_col, unauthorized_faces_col, humidity_log_col

# AI
try:
    import torch
    from facenet_pytorch import MTCNN, InceptionResnetV1
    AI_AVAILABLE = True
except ImportError:
    AI_AVAILABLE = False

app = Flask(__name__)
CORS(app)

# ==================== CONFIGURATION ====================
SECRET_KEY = "smart_safe_secret_2024"
COSINE_THRESHOLD = 0.60

# ── Humidity thresholds ──────────────────────────────────────────────────────
# Based on safe-storage research:
#   < 45%  → Ideal: no risk to documents, metals, electronics
#   45–65% → Warning: slow oxidation on metals, documents may curl over time
#   60–75% → Danger: active corrosion, mold can begin growing on paper/leather
#   > 75%  → Critical: rapid mold, severe corrosion, electronics damage
HUMIDITY_WARNING  = 65.0   # % — alert user, recommend desiccant check
HUMIDITY_CRITICAL = 75.0   # % — urgent alert, contents at immediate risk

# HiveMQ Cloud (TLS)
MQTT_BROKER = "fff3ee6e50da4b1db9eed783b4a72b85.s1.eu.hivemq.cloud"
MQTT_PORT = 8883
MQTT_USER = "esp32_device"
MQTT_PASS = "@p6ERgjf9wuhPA!"
MQTT_CMD_TOPIC = "safe/lock/command"       # publish lock_on / lock_off
MQTT_STATUS_TOPIC = "safe/lock/status"     # subscribe to Locked / Unlocked
MQTT_HUMIDITY_TOPIC = "safe/sensor/humidity"  # subscribe to humidity

# ISRG Root X1 certificate (same as in ESP32)
ROOT_CA = """-----BEGIN CERTIFICATE-----
MIIFazCCA1OgAwIBAgIRAIIQz7DSQONZRGPgu2OCiwAwDQYJKoZIhvcNAQELBQAw
TzELMAkGA1UEBhMCVVMxKTAnBgNVBAoTIEludGVybmV0IFNlY3VyaXR5IFJlc2Vh
cmNoIEdyb3VwMRUwEwYDVQQDEwxJU1JHIFJvb3QgWDEwHhcNMTUwNjA0MTEwNDM4
WhcNMzUwNjA0MTEwNDM4WjBPMQswCQYDVQQGEwJVUzEpMCcGA1UEChMgSW50ZXJu
ZXQgU2VjdXJpdHkgUmVzZWFyY2ggR3JvdXAxFTATBgNVBAMTDElTUkcgUm9vdCBY
MTCCAiIwDQYJKoZIhvcNAQEBBQADggIPADCCAgoCggIBAK3oJHP0FDfzm54rVygc
h77ct984kIxuPOZXoHj3dcKi/vVqbvYATyjb3miGbESTtrFj/RQSa78f0uoxmyF+
0TM8ukj13Xnfs7j/EvEhmkvBioZxaUpmZmyPfjxwv60pIgbz5MDmgK7iS4+3mX6U
A5/TR5d8mUgjU+g4rk8Kb4Mu0UlXjIB0ttov0DiNewNwIRt18jA8+o+u3dpjq+sW
T8KOEUt+zwvo/7V3LvSye0rgTBIlDHCNAymg4VMk7BPZ7hm/ELNKjD+Jo2FR3qyH
B5T0Y3HsLuJvW5iB4YlcNHlsdu87kGJ55tukmi8mxdAQ4Q7e2RCOFvu396j3x+UC
B5iPNgiV5+I3lg02dZ77DnKxHZu8A/lJBdiB3QW0KtZB6awBdpUKD9jf1b0SHzUv
KBds0pjBqAlkd25HN7rOrFleaJ1/ctaJxQZBKT5ZPt0m9STJEadao0xAH0ahmbWn
OlFuhjuefXKnEgV4We0+UXgVCwOPjdAvBbI+e0ocS3MFEvzG6uBQE3xDk3SzynTn
jh8BCNAw1FtxNrQHusEwMFxIt4I7mKZ9YIqioymCzLq9gwQbooMDQaHWBfEbwrbw
qHyGO0aoSCqI3Haadr8faqU9GY/rOPNk3sgrDQoo//fb4hVC1CLQJ13hef4Y53CI
rU7m2Ys6xt0nUW7/vGT1M0NPAgMBAAGjQjBAMA4GA1UdDwEB/wQEAwIBBjAPBgNV
HRMBAf8EBTADAQH/MB0GA1UdDgQWBBR5tFnme7bl5AFzgAiIyBpY9umbbjANBgkq
hkiG9w0BAQsFAAOCAgEAVR9YqbyyqFDQDLHYGmkgJykIrGF1XIpu+ILlaS/V9lZL
ubhzEFnTIZd+50xx+7LSYK05qAvqFyFWhfFQDlnrzuBZ6brJFe+GnY+EgPbk6ZGQ
3BebYhtF8GaV0nxvwuo77x/Py9auJ/GpsMiu/X1+mvoiBOv/2X/qkSsisRcOj/KK
NFtY2PwByVS5uCbMiogziUwthDyC3+6WVwW6LLv3xLfHTjuCvjHIInNzktHCgKQ5
ORAzI4JMPJ+GslWYHb4phowim57iaztXOoJwTdwJx4nLCgdNbOhdjsnvzqvHu7Ur
TkXWStAmzOVyyghqpZXjFaH3pO3JLF+l+/+sKAIuvtd7u+Nxe5AW0wdeRlN8NwdC
jNPElpzVmbUq4JUagEiuTDkHzsxHpFKVK7q4+63SM1N95R1NbdWhscdCb+ZAJzVc
oyi3B43njTOQ5yOf+1CceWxG1bQVs5ZufpsMljq4Ui0/1lvh+wjChP4kqKOJ2qxq
4RgqsahDYVvTH9w7jXbyLeiNdd8XM2w9U/t7y0Ff/9yi0GE44Za4rF2LN9d11TPA
mRGunUHBcnWEvgJBQl9nJEiU0Zsnvgc/ubhPgXRR4Xq37Z0j4r7g1SgEEzwxA57d
emyPxgcYxn/eR44/KJ4EBs+lVDR3veyJm+kXQ99b21/+jh5Xos1AnX5iItreGCc=
-----END CERTIFICATE-----"""

# Global state
safe_state = {"state": "closed", "humidity": 0.0, "last_updated": None}
mqtt_client = None
_ai_cache = {}

# ==================== AI Helpers ====================
def load_face_models():
    if _ai_cache.get("ready"):
        return _ai_cache
    if not AI_AVAILABLE:
        _ai_cache["ready"] = False
        return _ai_cache
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[AI] Loading MTCNN + FaceNet on {device}")
    mtcnn = MTCNN(image_size=160, margin=20, min_face_size=40,
                  keep_all=False, device=device, post_process=True)
    facenet = InceptionResnetV1(pretrained="vggface2").eval().to(device)
    _ai_cache.update({"mtcnn": mtcnn, "facenet": facenet, "device": device, "ready": True})
    print("[AI] Models loaded")
    return _ai_cache

def extract_embedding(pil_img):
    models = load_face_models()
    if not models.get("ready"):
        return None, False
    face_tensor = models["mtcnn"](pil_img)
    if face_tensor is None:
        return None, False
    with torch.no_grad():
        emb = models["facenet"](face_tensor.unsqueeze(0))
    return emb.cpu().numpy().flatten(), True

def cosine_similarity(a, b):
    a = np.array(a, dtype=np.float32)
    b = np.array(b, dtype=np.float32)
    norm = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / norm) if norm > 0 else 0.0

def b64_to_pil(b64_str):
    if "," in b64_str:
        b64_str = b64_str.split(",", 1)[1]
    return Image.open(io.BytesIO(base64.b64decode(b64_str))).convert("RGB")

def make_thumbnail(pil_img, size=(80,80)):
    thumb = pil_img.copy()
    thumb.thumbnail(size)
    buf = io.BytesIO()
    thumb.save(buf, format="JPEG", quality=60)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

def verify_face(pil_img):
    models = load_face_models()
    if not models.get("ready"):
        return {"authorized": False, "face_found": False, "ai_available": False,
                "message": "AI models not loaded"}

    query_emb, face_found = extract_embedding(pil_img)
    if not face_found:
        return {"authorized": False, "face_found": False, "ai_available": True,
                "message": "No face detected"}

    enrolled = list(enrolled_faces_col.find({}, {"name": 1, "embedding": 1}))
    if not enrolled:
        return {"authorized": False, "face_found": True, "ai_available": True,
                "message": "No enrolled faces"}

    best_sim = -1.0
    best_name = None
    for doc in enrolled:
        sim = cosine_similarity(query_emb, doc["embedding"])
        if sim > best_sim:
            best_sim = sim
            best_name = doc["name"]

    authorized = best_sim >= COSINE_THRESHOLD
    return {
        "authorized": authorized,
        "name": best_name if authorized else None,
        "confidence": round(best_sim, 4),
        "face_found": True,
        "ai_available": True,
        "method": "embedding_cosine",
        "threshold": COSINE_THRESHOLD,
        "message": None,
        "embedding": query_emb.tolist()
    }

# ==================== Secure MQTT with HiveMQ Cloud ====================
def setup_mqtt():
    global mqtt_client
    if not MQTT_AVAILABLE:
        print("[MQTT] paho-mqtt not installed. MQTT disabled.")
        return

    # Write root CA to a temporary file
    import tempfile
    ca_file = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.pem') as f:
            f.write(ROOT_CA)
            ca_file = f.name

        client = mqtt.Client(client_id="flask_bridge_" + str(int(time.time())))
        client.tls_set(ca_certs=ca_file, certfile=None, keyfile=None,
                       cert_reqs=ssl.CERT_REQUIRED, tls_version=ssl.PROTOCOL_TLS)
        client.username_pw_set(MQTT_USER, MQTT_PASS)

        def on_connect(client, userdata, flags, rc):
            if rc == 0:
                client.subscribe(MQTT_STATUS_TOPIC)
                client.subscribe(MQTT_HUMIDITY_TOPIC)
                print("[MQTT] Subscribed to state and humidity topics")
            else:
                print(f"[MQTT] Connection failed with code {rc}")

        def on_message(client, userdata, msg):
            payload = msg.payload.decode()
            safe_state["last_updated"] = datetime.datetime.now().isoformat()
            if msg.topic == MQTT_STATUS_TOPIC:
                # ESP32 sends "Locked" or "Unlocked"
                state_str = payload.lower()
                safe_state["state"] = "open" if state_str == "unlocked" else "closed"
                print(f"[MQTT] Lock status: {payload}")
            elif msg.topic == MQTT_HUMIDITY_TOPIC:
                try:
                    val = float(payload)
                    safe_state["humidity"] = val

                    # ── Determine alert level ────────────────────────────────
                    if val >= HUMIDITY_CRITICAL:
                        level = "critical"
                        reason = (
                            f"Humidity {val:.1f}% exceeds critical threshold ({HUMIDITY_CRITICAL}%). "
                            "Immediate risk of mold growth, metal corrosion and electronics damage."
                        )
                    elif val >= HUMIDITY_WARNING:
                        level = "warning"
                        reason = (
                            f"Humidity {val:.1f}% exceeds warning threshold ({HUMIDITY_WARNING}%). "
                            "Slow oxidation and document degradation may begin. Check desiccant."
                        )
                    else:
                        level = "ok"
                        reason = None

                    safe_state["humidity_level"] = level
                    safe_state["humidity_reason"] = reason

                    # Persist to DB, including alert metadata
                    humidity_log_col.insert_one({
                        "value": val,
                        "level": level,
                        "reason": reason,
                        "timestamp": datetime.datetime.utcnow()
                    })

                    if level != "ok":
                        print(f"[HUMIDITY ALERT] {level.upper()} — {reason}")
                    print(f"[MQTT] Humidity saved: {val}%")
                except ValueError:
                    print(f"[MQTT] Invalid humidity value: {payload}")

        client.on_connect = on_connect
        client.on_message = on_message

        client.connect(MQTT_BROKER, MQTT_PORT, 60)
        client.loop_start()
        mqtt_client = client
        print(f"[MQTT] Connected securely to {MQTT_BROKER}:{MQTT_PORT}")

    except Exception as e:
        print(f"[MQTT] Setup error: {e}")
    finally:
        # Clean up temp file after connection (optional)
        if ca_file and os.path.exists(ca_file):
            try:
                os.unlink(ca_file)
            except:
                pass

def mqtt_publish(topic, payload):
    if mqtt_client:
        mqtt_client.publish(topic, payload)
        return True
    return False

# ==================== Auth Helpers ====================
def make_token(user_id, username, role):
    return jwt.encode({
        "user_id": user_id,
        "username": username,
        "role": role,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=8)
    }, SECRET_KEY, algorithm="HS256")

def require_token(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get("Authorization", "").replace("Bearer ", "")
        if not token:
            return jsonify({"error": "No token provided"}), 401
        try:
            request.user = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401
        return f(*args, **kwargs)
    return decorated

def require_admin(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get("Authorization", "").replace("Bearer ", "")
        if not token:
            return jsonify({"error": "No token provided"}), 401
        try:
            user = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        except:
            return jsonify({"error": "Invalid token"}), 401
        if user.get("role") != "admin":
            return jsonify({"error": "Admin access required"}), 403
        request.user = user
        return f(*args, **kwargs)
    return decorated

def log_access(user, method, result):
    access_log_col.insert_one({
        "user": user,
        "method": method,
        "result": result,
        "timestamp": datetime.datetime.utcnow()
    })

# ==================== Routes ====================
@app.route("/")
def index():
    return jsonify({"status": "Smart Safe API", "version": "4.1"})

@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json()
    user = users_col.find_one({"username": data.get("username"), "password": data.get("password")})
    if not user:
        return jsonify({"error": "Invalid credentials"}), 401
    token = make_token(str(user["_id"]), user["username"], user["role"])
    return jsonify({"token": token, "username": user["username"], "role": user["role"]})

@app.route("/api/verify", methods=["POST"])
@require_token
def verify():
    image_b64 = request.get_json().get("image", "")
    if not image_b64:
        return jsonify({"error": "No image"}), 400
    try:
        pil_img = b64_to_pil(image_b64)
    except:
        return jsonify({"error": "Invalid image"}), 400

    result = verify_face(pil_img)
    log_access(result.get("name") or "unknown", "face",
               "authorized" if result["authorized"] else "denied")

    if not result["authorized"] and result.get("face_found"):
        thumbnail = make_thumbnail(pil_img)
        unauthorized_faces_col.insert_one({
            "name": result.get("name"),
            "confidence": result["confidence"],
            "thumbnail": thumbnail,
            "full_image": image_b64,
            "embedding": result.get("embedding"),
            "timestamp": datetime.datetime.utcnow(),
            "verified_by": request.user["username"]
        })

    result.pop("embedding", None)

    # Send MQTT command to ESP32: lock_off = unlock (open), lock_on = lock (close)
    if result["authorized"]:
        mqtt_publish(MQTT_CMD_TOPIC, "lock_off")
    else:
        mqtt_publish(MQTT_CMD_TOPIC, "lock_on")

    return jsonify(result)

@app.route("/api/open", methods=["POST"])
@require_token
def open_safe():
    cmd = request.get_json().get("command", "open")
    if cmd == "open":
        mqtt_payload = "lock_off"
    elif cmd == "close":
        mqtt_payload = "lock_on"
    else:
        return jsonify({"error": "Invalid command"}), 400
    published = mqtt_publish(MQTT_CMD_TOPIC, mqtt_payload)
    log_access(request.user["username"], "manual", cmd)
    return jsonify({"status": "ok", "command": cmd, "mqtt": published})

@app.route("/api/sensor", methods=["GET"])
@require_token
def sensor():
    data = dict(safe_state)
    # Compute live level in case state was set before thresholds were defined
    h = data.get("humidity", 0.0)
    if h >= HUMIDITY_CRITICAL:
        data["humidity_level"]  = "critical"
        data["humidity_reason"] = (
            f"Humidity {h:.1f}% exceeds critical threshold ({HUMIDITY_CRITICAL}%). "
            "Immediate risk of mold growth, metal corrosion and electronics damage."
        )
    elif h >= HUMIDITY_WARNING:
        data["humidity_level"]  = "warning"
        data["humidity_reason"] = (
            f"Humidity {h:.1f}% exceeds warning threshold ({HUMIDITY_WARNING}%). "
            "Slow oxidation and document degradation may begin. Check desiccant."
        )
    else:
        data["humidity_level"]  = "ok"
        data["humidity_reason"] = None
    data["humidity_warning_threshold"]  = HUMIDITY_WARNING
    data["humidity_critical_threshold"] = HUMIDITY_CRITICAL
    return jsonify(data)

@app.route("/api/humidity/alerts", methods=["GET"])
@require_token
def humidity_alerts():
    """Return the last N humidity readings that triggered a warning or critical alert."""
    limit = int(request.args.get("limit", 50))
    cursor = humidity_log_col.find(
        {"level": {"$in": ["warning", "critical"]}},
        {"_id": 0}
    ).sort("timestamp", -1).limit(limit)
    alerts = list(cursor)
    alerts.reverse()
    return jsonify(alerts)

@app.route("/api/ai/status", methods=["GET"])
@require_token
def ai_status():
    models = load_face_models()
    return jsonify({
        "facenet_loaded": models.get("ready", False),
        "device": models.get("device", "unknown"),
        "mode": "embedding_cosine",
        "threshold": COSINE_THRESHOLD
    })

@app.route("/api/humidity/history", methods=["GET"])
@require_token
def humidity_history():
    limit = int(request.args.get("limit", 100))
    cursor = humidity_log_col.find({}, {"_id": 0}).sort("timestamp", -1).limit(limit)
    history = list(cursor)
    history.reverse()
    return jsonify(history)

# ------------------------- Admin‑only Routes -------------------------
@app.route("/api/history", methods=["GET"])
@require_admin
def history():
    limit = int(request.args.get("limit", 50))
    cursor = access_log_col.find({}, {"_id": 0}).sort("timestamp", -1).limit(limit)
    return jsonify(list(cursor))

@app.route("/api/unauthorized", methods=["GET"])
@require_admin
def unauthorized():
    limit = int(request.args.get("limit", 50))
    cursor = unauthorized_faces_col.find({}, {"full_image": 0}).sort("timestamp", -1).limit(limit)
    items = []
    for doc in cursor:
        doc["_id"] = str(doc["_id"])
        items.append(doc)
    return jsonify(items)

@app.route("/api/faces", methods=["GET"])
@require_admin
def get_faces():
    # Include _id so that frontend can delete by id
    cursor = enrolled_faces_col.find({})
    faces = []
    for doc in cursor:
        doc["_id"] = str(doc["_id"])
        faces.append(doc)
    return jsonify(faces)

@app.route("/api/faces", methods=["POST"])
@require_admin
def enroll_face():
    data = request.get_json()
    name = data.get("name", "").strip()
    images = data.get("images") or ([data["image"]] if data.get("image") else [])
    if not name or not images:
        return jsonify({"error": "Name and at least one image required"}), 400

    models = load_face_models()
    if not models.get("ready"):
        return jsonify({"error": "AI models not ready"}), 503

    embeddings = []
    thumbnail = None
    for b64 in images[:5]:
        try:
            pil_img = b64_to_pil(b64)
        except:
            continue
        emb, found = extract_embedding(pil_img)
        if not found:
            continue
        embeddings.append(emb.tolist())
        if thumbnail is None:
            thumbnail = make_thumbnail(pil_img)

    if not embeddings:
        return jsonify({"error": "No valid face detected in any image"}), 422

    mean_emb = np.mean(np.array(embeddings), axis=0).tolist()
    enrolled_faces_col.insert_one({
        "name": name,
        "embedding": mean_emb,
        "thumbnail": thumbnail,
        "created": datetime.datetime.utcnow()
    })

    dataset_dir = "dataset"
    os.makedirs(dataset_dir, exist_ok=True)
    person_dir = os.path.join(dataset_dir, name)
    os.makedirs(person_dir, exist_ok=True)
    saved_paths = []
    for i, b64 in enumerate(images[:5]):
        try:
            img = b64_to_pil(b64)
            fname = f"enroll_{int(time.time())}_{i}.jpg"
            path = os.path.join(person_dir, fname)
            img.save(path, "JPEG")
            saved_paths.append(path)
        except:
            pass

    return jsonify({
        "status": "enrolled",
        "name": name,
        "frames_used": len(embeddings),
        "saved_to_dataset": saved_paths,
        "dataset_folder": person_dir
    })

@app.route("/api/faces/<face_id>", methods=["DELETE"])
@require_admin
def delete_face(face_id):
    result = enrolled_faces_col.delete_one({"_id": ObjectId(face_id)})
    if result.deleted_count:
        return jsonify({"status": "deleted"})
    return jsonify({"error": "Not found"}), 404

@app.route("/api/users", methods=["GET"])
@require_admin
def get_users():
    cursor = users_col.find({}, {"password": 0})
    users = []
    for u in cursor:
        u["_id"] = str(u["_id"])
        users.append(u)
    return jsonify(users)

@app.route("/api/users", methods=["POST"])
@require_admin
def add_user():
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")
    role = data.get("role", "user")
    if not username or not password:
        return jsonify({"error": "username and password required"}), 400
    if users_col.find_one({"username": username}):
        return jsonify({"error": "Username exists"}), 409
    users_col.insert_one({
        "username": username,
        "password": password,
        "role": role,
        "created_at": datetime.datetime.utcnow()
    })
    return jsonify({"status": "created"})

@app.route("/api/users/<user_id>", methods=["DELETE"])
@require_admin
def delete_user(user_id):
    users_col.delete_one({"_id": ObjectId(user_id)})
    return jsonify({"status": "deleted"})

# ==================== Main ====================
if __name__ == "__main__":
    os.makedirs("dataset", exist_ok=True)
    setup_mqtt()
    threading.Thread(target=load_face_models, daemon=True).start()
    print("\n🔐 Smart Safe API v4.1 (HiveMQ Cloud TLS)")
    print("   → http://localhost:5000")
    print("   → Admin: admin / admin123")
    print("   → User:  user1 / pass123")
    print("   → MQTT broker: " + MQTT_BROKER)
    app.run(debug=True, port=5000)