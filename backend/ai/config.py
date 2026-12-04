"""AI settings. Values change here, not inside module code."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
WEIGHTS_DIR = BASE_DIR / "weights"

# Default folder where AI outputs (mask, overlay, boxes image) are saved.
DEFAULT_OUTPUT_DIR = BASE_DIR.parent / "storage"

# ---------------- Model files ----------------
CLASSIFIER_PATH = WEIGHTS_DIR / "resnet50_crack_B_finetuned.keras"
SEGMENTER_PATH = WEIGHTS_DIR / "unet_resnet50_crack500_v2.keras"   # CHANGED: v2 weights
DETECTOR_PATH = WEIGHTS_DIR / "best_rdd_1024.pt"                   # CHANGED: new YOLO (RDD2022, 1024)

# ---------------- Model versions (spec: model versioning) ----------------
CLASSIFIER_VERSION = "v1.0"   # ResNet50 crack classification
DETECTOR_VERSION = "v2.0"     # CHANGED: YOLOv8s retrained on RDD2022 at 1024
SEGMENTER_VERSION = "v2.0"    # U-Net (ResNet50) crack segmentation
PIPELINE_VERSION = "0.1.0"

# ---------------- Prediction settings ----------------
CLASSIFIER_THRESHOLD = 0.5    # crack probability >= this -> CRACK
SEGMENTER_THRESHOLD = 0.5     # CHANGED BACK: 0.65 was best on Crack500 road crops, but missed cracks on walls
SEGMENTER_MIN_COMPONENT_FRACTION = 0.0002
# A real crack is thin and long. Thick blobs (shadows, patches, dark bands) are removed.
CRACK_MIN_LENGTH_FRACTION = 0.0    # TEMP (test): length filter OFF. Earlier value 0.04 (4% of the image diagonal)
CRACK_MAX_WIDTH_FRACTION = 1.0     # TEMP (test): width filter OFF. Earlier value 0.028 removed thick cracks
                                   # (if wide cracks disappear from the mask, raise this to ~0.05)
DETECTOR_CONF = 0.25          # YOLO minimum confidence
DETECTOR_LOW_CONF = 0.5

# NEW: YOLO input size. Small images did better at 640, big images at 1024 (checked on test photos).
# These are used only after detection/predictor.py is updated to read them.
DETECTOR_IMGSZ_SMALL = 640
DETECTOR_IMGSZ_LARGE = 1024
DETECTOR_SMALL_SIDE = 800     # longer side <= this -> use DETECTOR_IMGSZ_SMALL

# NEW: U-Net is run in overlapping tiles on the whole image (same way as the standalone test script).
SEGMENTER_TILE = 384          # tile size (used when the model accepts any input size)
SEGMENTER_TILE_OVERLAP = 64
SEGMENTER_MAX_SIDE = 1024     # longer image side is shrunk to this before U-Net (CPU speed); mask is scaled back

# Preprocessing must match what was used in training.
CLASSIFIER_USE_PREPROCESS = False   # True -> resnet50.preprocess_input
CLASSIFIER_DIV_255 = False          # True -> image / 255
# CHANGED: the standalone test script that gave good wall results ran the v2 U-Net
# with resnet50.preprocess_input. VERIFY on 2-3 wall images: if the mask looks worse,
# set this back to False.
SEGMENTER_USE_PREPROCESS = True
SEGMENTER_DIV_255 = False

# ---------------- Image quality checks (Stage 2) ----------------
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
MAX_FILE_SIZE_MB = 20
MIN_IMAGE_SIDE = 224          # smaller side in pixels
BLUR_THRESHOLD = 800.0         # Laplacian variance below this -> blurry (tune later)
LOW_LIGHT_THRESHOLD = 50      # mean brightness (0-255) below this -> too dark

# ---------------- Text shown with every result ----------------
DISCLAIMER = (
    "AI-based assessment for inspection support only. "
    "It is not a structural safety evaluation. "
    "A qualified engineer must review the findings."
)

MIN_CONTRAST_STD = 10         # std of brightness below this -> almost blank image
BLUR_CHECK_WIDTH = 512        # image is resized to this width before blur check