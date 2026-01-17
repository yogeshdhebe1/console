"""
TensorFlow Object Detection with Tracking + Google Gemini Verification
- Uses TensorFlow's pre-trained models
- Real-time webcam detection
- Object counting and distance estimation
- Verifies unknown objects with Google Gemini API
- No person detection

Python: 3.9+
Install:
pip install tensorflow opencv-python numpy pillow google-generativeai
"""

import cv2
import numpy as np
import tensorflow as tf
from collections import defaultdict, deque
import urllib.request
import tarfile
import os
import base64
import time
from typing import Optional, Dict, Tuple
import google.generativeai as genai

# ==============================
# CONFIGURATION
# ==============================

# TensorFlow Model Selection
MODEL_NAME = 'ssd_mobilenet_v2'
CONFIDENCE_THRESHOLD = 0.4
MIN_TRACK_FRAMES = 3
FOCAL_LENGTH = 800

# Google Gemini API Configuration
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', 'AIzaSyBMoC0PDqkeW0gLt1PihFxZ9UcQ0_AwO2s')
GEMINI_MODEL = "gemini-1.5-flash"  # Fast and efficient
VERIFY_UNKNOWN_OBJECTS = True
GEMINI_TIMEOUT = 10

# Model URLs
MODELS = {
    'ssd_mobilenet_v2': {
        'url': 'http://download.tensorflow.org/models/object_detection/tf2/20200711/ssd_mobilenet_v2_320x320_coco17_tpu-8.tar.gz',
        'name': 'ssd_mobilenet_v2_320x320_coco17_tpu-8'
    },
    'efficientdet': {
        'url': 'http://download.tensorflow.org/models/object_detection/tf2/20200711/efficientdet_d0_coco17_tpu-32.tar.gz',
        'name': 'efficientdet_d0_coco17_tpu-32'
    }
}

# COCO dataset labels
COCO_LABELS = {
    1: 'person', 2: 'bicycle', 3: 'car', 4: 'motorcycle', 5: 'airplane',
    6: 'bus', 7: 'train', 8: 'truck', 9: 'boat', 10: 'traffic light',
    11: 'fire hydrant', 13: 'stop sign', 14: 'parking meter', 15: 'bench',
    16: 'bird', 17: 'cat', 18: 'dog', 19: 'horse', 20: 'sheep',
    21: 'cow', 22: 'elephant', 23: 'bear', 24: 'zebra', 25: 'giraffe',
    27: 'backpack', 28: 'umbrella', 31: 'handbag', 32: 'tie', 33: 'suitcase',
    34: 'frisbee', 35: 'skis', 36: 'snowboard', 37: 'sports ball', 38: 'kite',
    39: 'baseball bat', 40: 'baseball glove', 41: 'skateboard', 42: 'surfboard',
    43: 'tennis racket', 44: 'bottle', 46: 'wine glass', 47: 'cup',
    48: 'fork', 49: 'knife', 50: 'spoon', 51: 'bowl', 52: 'banana',
    53: 'apple', 54: 'sandwich', 55: 'orange', 56: 'broccoli', 57: 'carrot',
    58: 'hot dog', 59: 'pizza', 60: 'donut', 61: 'cake', 62: 'chair',
    63: 'couch', 64: 'potted plant', 65: 'bed', 67: 'dining table',
    70: 'toilet', 72: 'tv', 73: 'laptop', 74: 'mouse', 75: 'remote',
    76: 'keyboard', 77: 'cell phone', 78: 'microwave', 79: 'oven',
    80: 'toaster', 81: 'sink', 82: 'refrigerator', 84: 'book',
    85: 'clock', 86: 'vase', 87: 'scissors', 88: 'teddy bear',
    89: 'hair drier', 90: 'toothbrush'
}

# Object heights (meters)
OBJECT_HEIGHTS = {
    'bottle': 0.25, 'cup': 0.12, 'laptop': 0.3, 'cell phone': 0.15,
    'keyboard': 0.03, 'mouse': 0.05, 'chair': 0.9, 'couch': 0.7,
    'tv': 0.7, 'book': 0.25, 'clock': 0.2, 'vase': 0.3,
    'backpack': 0.45, 'handbag': 0.3, 'suitcase': 0.6
}

# ==============================
# GOOGLE GEMINI VERIFIER
# ==============================

class GeminiObjectVerifier:
    """Verify and identify unknown objects using Google Gemini API"""
    
    def __init__(self, api_key: str):
        """Initialize Gemini API"""
        if not api_key or api_key == 'your-api-key-here':
            print("[WARNING] Gemini API key not set. Set GEMINI_API_KEY environment variable")
            print("[WARNING] Object verification disabled")
            self.enabled = False
            return
        
        try:
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel(GEMINI_MODEL)
            self.enabled = True
            print("[INFO] Gemini API initialized successfully")
        except Exception as e:
            print(f"[ERROR] Failed to initialize Gemini: {e}")
            self.enabled = False
        
        self.verification_cache = {}  # Cache verifications
        self.failed_verifications = set()  # Track failed ones
    
    def encode_image_to_base64(self, frame: np.ndarray, bbox: Tuple[int, int, int, int]) -> str:
        """Extract bounding box region and encode to base64"""
        try:
            x1, y1, x2, y2 = bbox
            roi = frame[y1:y2, x1:x2]
            
            if roi.size == 0:
                return None
            
            # Encode to JPEG
            success, buffer = cv2.imencode('.jpg', roi, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if not success:
                return None
            
            # Convert to base64
            base64_image = base64.b64encode(buffer).decode('utf-8')
            return base64_image
        except Exception as e:
            print(f"[ERROR] Failed to encode image: {e}")
            return None
    
    def verify_object(self, frame: np.ndarray, label: str, bbox: Tuple[int, int, int, int], 
                     confidence: float) -> Dict:
        """
        Verify object using Gemini API
        
        Returns:
            {
                'original_label': str,
                'verified_label': str,
                'confidence': float,
                'is_correct': bool,
                'description': str,
                'source': 'gemini' or 'cache' or 'failed'
            }
        """
        if not self.enabled:
            return {
                'original_label': label,
                'verified_label': label,
                'confidence': confidence,
                'is_correct': True,
                'description': 'Gemini verification disabled',
                'source': 'default'
            }
        
        # Check cache first
        cache_key = f"{label}_{confidence:.2f}"
        if cache_key in self.verification_cache:
            result = self.verification_cache[cache_key]
            result['source'] = 'cache'
            return result
        
        # Skip if already failed
        if cache_key in self.failed_verifications:
            return {
                'original_label': label,
                'verified_label': label,
                'confidence': confidence,
                'is_correct': True,
                'description': 'Previous verification failed',
                'source': 'failed'
            }
        
        try:
            # Encode image
            base64_image = self.encode_image_to_base64(frame, bbox)
            if not base64_image:
                self.failed_verifications.add(cache_key)
                return {
                    'original_label': label,
                    'verified_label': label,
                    'confidence': confidence,
                    'is_correct': True,
                    'description': 'Could not extract region',
                    'source': 'failed'
                }
            
            # Create prompt for verification
            prompt = f"""Analyze this image and identify the main object.

Original Detection: {label} (confidence: {confidence:.0%})

Please respond with ONLY a JSON object (no markdown, no explanation):
{{
    "object_name": "the correct name of the main object",
    "confidence": 0.95,
    "is_correct": true/false,
    "description": "brief description of what you see"
}}

If the original label is correct, set is_correct to true.
If the original label is incorrect, provide the correct name."""
            
            # Call Gemini API
            print(f"[INFO] Verifying '{label}' with Gemini...")
            response = self.model.generate_content([
                {
                    "mime_type": "image/jpeg",
                    "data": base64_image,
                },
                prompt
            ])
            
            # Parse response
            response_text = response.text.strip()
            
            # Remove markdown if present
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            if response_text.startswith('```'):
                response_text = response_text[3:]
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            
            import json
            result_data = json.loads(response_text)
            
            result = {
                'original_label': label,
                'verified_label': result_data.get('object_name', label),
                'confidence': result_data.get('confidence', confidence),
                'is_correct': result_data.get('is_correct', True),
                'description': result_data.get('description', ''),
                'source': 'gemini'
            }
            
            # Cache result
            self.verification_cache[cache_key] = result
            print(f"[SUCCESS] Verification: {label} -> {result['verified_label']} "
                  f"(correct: {result['is_correct']})")
            
            return result
        
        except Exception as e:
            print(f"[ERROR] Gemini verification failed: {e}")
            self.failed_verifications.add(cache_key)
            return {
                'original_label': label,
                'verified_label': label,
                'confidence': confidence,
                'is_correct': True,
                'description': f'Verification error: {str(e)}',
                'source': 'error'
            }


# ==============================
# TENSORFLOW DETECTOR
# ==============================

class TensorFlowDetector:
    """TensorFlow object detection model"""
    
    def __init__(self, model_name):
        self.model_name = model_name
        self.model = None
        self.load_model()
    
    def download_model(self):
        """Download TensorFlow model if not exists"""
        model_info = MODELS[self.model_name]
        model_dir = model_info['name']
        
        if os.path.exists(model_dir):
            print(f"[INFO] Model already downloaded: {model_dir}")
            return model_dir
        
        print(f"[INFO] Downloading {self.model_name} model...")
        print("[INFO] This may take a few minutes...")
        
        tar_file = f"{model_dir}.tar.gz"
        urllib.request.urlretrieve(model_info['url'], tar_file)
        
        print("[INFO] Extracting model...")
        with tarfile.open(tar_file, 'r:gz') as tar:
            tar.extractall()
        
        os.remove(tar_file)
        print(f"[INFO] Model downloaded to: {model_dir}")
        
        return model_dir
    
    def load_model(self):
        """Load TensorFlow SavedModel"""
        model_dir = self.download_model()
        model_path = os.path.join(model_dir, 'saved_model')
        
        print(f"[INFO] Loading TensorFlow model from: {model_path}")
        self.model = tf.saved_model.load(model_path)
        self.detect_fn = self.model.signatures['serving_default']
        print("[INFO] Model loaded successfully!")
    
    def detect(self, frame):
        """Run detection on frame"""
        image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        input_tensor = tf.convert_to_tensor(image_rgb)
        input_tensor = input_tensor[tf.newaxis, ...]
        
        detections = self.detect_fn(input_tensor)
        
        num_detections = int(detections.pop('num_detections'))
        detections = {key: value[0, :num_detections].numpy()
                     for key, value in detections.items()}
        detections['num_detections'] = num_detections
        detections['detection_classes'] = detections['detection_classes'].astype(np.int64)
        
        return detections


# ==============================
# OBJECT TRACKER
# ==============================

class ObjectTracker:
    """Simple object tracker with verification status"""
    
    def __init__(self):
        self.next_id = 0
        self.tracked_objects = {}
        self.max_disappeared = 15
    
    def update(self, detections):
        """Update tracker with new detections"""
        if len(detections) == 0:
            for obj_id in list(self.tracked_objects.keys()):
                self.tracked_objects[obj_id]['disappeared'] += 1
                if self.tracked_objects[obj_id]['disappeared'] > self.max_disappeared:
                    del self.tracked_objects[obj_id]
            return self.tracked_objects
        
        if len(self.tracked_objects) == 0:
            for det in detections:
                self.tracked_objects[self.next_id] = {
                    'bbox': det['bbox'],
                    'label': det['label'],
                    'verified_label': det.get('verified_label', det['label']),
                    'confidence': det['confidence'],
                    'disappeared': 0,
                    'frames_seen': 1,
                    'verification': det.get('verification')
                }
                det['track_id'] = self.next_id
                self.next_id += 1
        else:
            for det in detections:
                best_match = None
                best_iou = 0.3
                
                for obj_id, obj in self.tracked_objects.items():
                    iou = self.calculate_iou(det['bbox'], obj['bbox'])
                    if iou > best_iou:
                        best_iou = iou
                        best_match = obj_id
                
                if best_match is not None:
                    self.tracked_objects[best_match]['bbox'] = det['bbox']
                    self.tracked_objects[best_match]['label'] = det['label']
                    self.tracked_objects[best_match]['verified_label'] = det.get('verified_label', det['label'])
                    self.tracked_objects[best_match]['confidence'] = det['confidence']
                    self.tracked_objects[best_match]['disappeared'] = 0
                    self.tracked_objects[best_match]['frames_seen'] += 1
                    if 'verification' in det:
                        self.tracked_objects[best_match]['verification'] = det['verification']
                    det['track_id'] = best_match
                else:
                    self.tracked_objects[self.next_id] = {
                        'bbox': det['bbox'],
                        'label': det['label'],
                        'verified_label': det.get('verified_label', det['label']),
                        'confidence': det['confidence'],
                        'disappeared': 0,
                        'frames_seen': 1,
                        'verification': det.get('verification')
                    }
                    det['track_id'] = self.next_id
                    self.next_id += 1
        
        return self.tracked_objects
    
    def calculate_iou(self, box1, box2):
        """Calculate Intersection over Union"""
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])
        
        intersection = max(0, x2 - x1) * max(0, y2 - y1)
        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0


# ==============================
# VISUALIZATION
# ==============================

def estimate_distance(label, bbox, frame_height):
    """Estimate distance to object"""
    if label not in OBJECT_HEIGHTS:
        return None
    
    real_height = OBJECT_HEIGHTS[label]
    pixel_height = bbox[3] - bbox[1]
    
    if pixel_height <= 0:
        return None
    
    return (real_height * 800) / pixel_height


def draw_detection(frame, det, tracked_obj=None):
    """Draw bounding box and info with verification status"""
    bbox = det['bbox']
    original_label = det['label']
    verified_label = det.get('verified_label', original_label)
    confidence = det['confidence']
    verification = det.get('verification')
    
    x1, y1, x2, y2 = map(int, bbox)
    
    # Color based on verification status
    if verification and verification['source'] == 'gemini':
        if verification['is_correct']:
            color = (0, 255, 0)  # Green - verified correct
        else:
            color = (0, 0, 255)  # Red - incorrect, corrected
    elif confidence > 0.7:
        color = (0, 255, 0)  # Green - high confidence
    elif confidence > 0.5:
        color = (0, 255, 255)  # Yellow - medium confidence
    else:
        color = (0, 165, 255)  # Orange - low confidence
    
    # Draw box
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
    
    # Calculate distance
    distance = estimate_distance(verified_label, bbox, frame.shape[0])
    
    # Build label text
    if original_label != verified_label:
        text = f"{original_label} → {verified_label} {confidence:.0%}"
    else:
        text = f"{verified_label} {confidence:.0%}"
    
    if distance:
        text += f" | {distance:.2f}m"
    
    if tracked_obj and tracked_obj['frames_seen'] >= MIN_TRACK_FRAMES:
        text += " ✓"
    
    if verification and verification['source'] == 'gemini':
        text += " [Verified]"
    
    # Draw text background
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
    cv2.rectangle(frame, (x1, y1 - th - 10), (x1 + tw, y1), color, -1)
    cv2.putText(frame, text, (x1, y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2)


# ==============================
# MAIN PROGRAM
# ==============================

def main():
    print("[INFO] Initializing TensorFlow Object Detector...")
    detector = TensorFlowDetector(MODEL_NAME)
    tracker = ObjectTracker()
    
    print("[INFO] Initializing Google Gemini Verifier...")
    verifier = GeminiObjectVerifier(GEMINI_API_KEY)
    
    print("[INFO] Opening camera...")
    
    cap = None
    for camera_idx in [0, 1, 2]:
        print(f"[INFO] Trying camera index {camera_idx}...")
        test_cap = cv2.VideoCapture(camera_idx)
        ret, frame = test_cap.read()
        if ret and frame is not None:
            print(f"[SUCCESS] Camera {camera_idx} is working!")
            cap = test_cap
            break
        test_cap.release()
    
    if cap is None or not cap.isOpened():
        print("[ERROR] No camera found. Please check:")
        print("  1. Camera is connected")
        print("  2. No other app is using it")
        print("  3. Camera permissions are granted")
        return
    
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    
    print("[INFO] Warming up camera...")
    for i in range(10):
        ret, frame = cap.read()
        if ret and frame is not None and frame.size > 0:
            print(f"[INFO] Camera ready! Frame shape: {frame.shape}")
            break
    else:
        print("[ERROR] Camera warm-up failed")
        cap.release()
        return
    
    fps_history = deque(maxlen=30)
    frame_count = 0
    
    print("[INFO] Detection started! Press ESC to exit")
    print(f"[INFO] Using {MODEL_NAME}")
    print(f"[INFO] Confidence threshold: {CONFIDENCE_THRESHOLD}")
    print(f"[INFO] Gemini verification: {'ENABLED' if verifier.enabled else 'DISABLED'}")
    
    while True:
        start_time = cv2.getTickCount()
        ret, frame = cap.read()
        
        if not ret or frame is None or frame.size == 0:
            print("[WARNING] Failed to read frame, retrying...")
            continue
        
        frame_count += 1
        
        # Run TensorFlow detection
        tf_detections = detector.detect(frame)
        
        # Parse detections
        height, width = frame.shape[:2]
        detections = []
        
        for i in range(tf_detections['num_detections']):
            score = tf_detections['detection_scores'][i]
            if score < CONFIDENCE_THRESHOLD:
                continue
            
            class_id = tf_detections['detection_classes'][i]
            label = COCO_LABELS.get(class_id, f'unknown_{class_id}')
            
            # Skip person
            if label == 'person':
                continue
            
            # Get bbox
            bbox = tf_detections['detection_boxes'][i]
            y1, x1, y2, x2 = bbox
            x1 = int(x1 * width)
            y1 = int(y1 * height)
            x2 = int(x2 * width)
            y2 = int(y2 * height)
            
            bbox_coords = [x1, y1, x2, y2]
            
            det = {
                'bbox': bbox_coords,
                'label': label,
                'verified_label': label,
                'confidence': score
            }
            
            # Verify if not in COCO labels (unknown object)
            if label.startswith('unknown_') and verifier.enabled:
                print(f"[INFO] Unknown object detected: {label}")
                verification = verifier.verify_object(frame, label, bbox_coords, score)
                det['verified_label'] = verification['verified_label']
                det['verification'] = verification
            
            detections.append(det)
        
        # Update tracker
        tracked = tracker.update(detections)
        
        # Draw detections
        for det in detections:
            track_id = det.get('track_id')
            tracked_obj = tracked.get(track_id) if track_id else None
            draw_detection(frame, det, tracked_obj)
        
        # Count objects
        counts = defaultdict(int)
        for obj in tracked.values():
            if obj['frames_seen'] >= MIN_TRACK_FRAMES:
                label = obj.get('verified_label', obj['label'])
                counts[label] += 1
        
        # Calculate FPS
        end_time = cv2.getTickCount()
        fps = cv2.getTickFrequency() / (end_time - start_time)
        fps_history.append(fps)
        avg_fps = np.mean(fps_history)
        
        # Draw info panel
        overlay = frame.copy()
        panel_h = 110 + len(counts) * 30
        cv2.rectangle(overlay, (10, 10), (350, panel_h), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)
        
        cv2.putText(frame, "TensorFlow + Gemini Detection", (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.putText(frame, f"FPS: {avg_fps:.1f} | Frame: {frame_count}", (20, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        cv2.putText(frame, f"Gemini: {'ENABLED' if verifier.enabled else 'DISABLED'}", (20, 85),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0 if verifier.enabled else 100), 1)
        
        y = 110
        cv2.putText(frame, "Objects Tracked:", (20, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        y += 25
        
        for obj, count in sorted(counts.items()):
            cv2.putText(frame, f"  {obj}: {count}", (25, y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            y += 30
        
        cv2.imshow("TensorFlow + Gemini Object Detection", frame)
        
        if cv2.waitKey(1) & 0xFF == 27:
            break
    
    cap.release()
    cv2.destroyAllWindows()
    print("[INFO] Program closed")
    print(f"[STATS] Total frames processed: {frame_count}")
    print(f"[STATS] Verification cache size: {len(verifier.verification_cache)}")


if __name__ == "__main__":
    main()