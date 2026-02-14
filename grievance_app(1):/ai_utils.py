from PIL import Image
import cv2
import os
import hashlib

# ---------------- DUPLICATE IMAGE HASH (NO NUMPY / SCIPY) ----------------
def get_image_hash(image_path):
    """
    Uses SHA256 hash of image bytes
    Safe, fast, no binary dependency
    """
    with open(image_path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()

# ---------------- DEPARTMENT CLASSIFICATION ----------------
def classify_department(image_path):
    name = os.path.basename(image_path).lower()

    if "road" in name or "pothole" in name:
        return "Roads Department"
    if "water" in name or "pipe" in name:
        return "Water Supply Department"
    if "garbage" in name or "waste" in name:
        return "Sanitation Department"
    if "electric" in name or "pole" in name:
        return "Electricity Department"

    # Lightweight vision fallback (OpenCV only)
    try:
        img = cv2.imread(image_path, 0)
        edges = cv2.Canny(img, 100, 200)
        if edges.mean() > 60:
            return "Public Works Department"
    except:
        pass

    return "General Department"