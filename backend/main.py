import os
import sys
import shutil
import uuid
import re
import json
import math
import csv
import cv2
import numpy as np
import traceback
import io
import zipfile
import fitz  # PyMuPDF
from typing import List, Optional, Dict, Any
from PIL import Image, ImageDraw
import openpyxl
from dotenv import load_dotenv

import re
from fastapi import FastAPI, File, UploadFile, HTTPException, Body, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import logging

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from paddleocr import PaddleOCR

load_dotenv()
# Import utils
try:
    from utils.utilss import (
        advanced_nms, 
        filter_line_tilt, 
        filter_line_hor, 
        filter_line_ver, 
        break_cross_and_t_junctions_strict, 
        point2point_tilt,
        concat_lines_hor,
        concat_lines_ver,
        extend_lines_to_intersect,
        extend_lines_to_components,
        filter_bbox_edges,
        filter_inbbox_edges
    )
    from utils.plot import draw_detection_with_lines,create_white_canvas
except ImportError as e:
    print(f"Error importing utils: {e}")
    # Define dummy advanced_nms to prevent NameError if detection_model is somehow loaded
    def advanced_nms(*args, **kwargs): return args[0]

# Import detection logic
try:
    from sahi import AutoDetectionModel
    from sahi.predict import get_sliced_prediction
except ImportError as e:
    print(f"Warning: SAHI Import error: {e}. Ensure requirements are installed.")

# Initialize FastAPI app
app = FastAPI(title="PID Detection System")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create directories
for dir_path in ["static/uploads", "static/results", "static/js", "static/css"]:
    os.makedirs(dir_path, exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

import state
from state import CATEGORY_COLORS, CATEGORY_CN_MAP, CATEGORY_KEYWORDS
import dwg

# Global models
detection_model = None
detection_model1 = None
ocr_model = None
ocr_model1 = None

import threading
_detection_lock = threading.Lock()
_ocr_lock = threading.Lock()

def load_servers(file_path: str = "servers_config.json") -> Dict[str, Any]:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f).get("mcpServers", {})

def load_models():
    global detection_model, detection_model1, ocr_model, ocr_model1
    # Clear state for new detection
    state.boxes = []
    state.lines = []
    state.texts = []
    if detection_model is None:
        # Check for weights file
        current_dir = os.path.dirname(os.path.abspath(__file__))
        yolo_path = os.path.join(current_dir, "weights", "last.pt")
        yolo_path1 = os.path.join(current_dir, "weights", "best_l.pt")
        
        if not os.path.exists(yolo_path):
            print(f"Warning: Weights file not found at {yolo_path}")
        else:
            try:
                detection_model = AutoDetectionModel.from_pretrained(
                    model_type="yolov11",
                    model_path=yolo_path,
                    confidence_threshold=0.5,
                    device='cpu'
                )
                detection_model1 = AutoDetectionModel.from_pretrained(
                    model_type="yolov11",
                    model_path=yolo_path1,
                    confidence_threshold=0.5,
                    device='cpu'
                )
                detection_model.load_model()
                print("YOLO model loaded.")
            except Exception as e:
                print(f"Error loading YOLO model: {e}")
    
    if ocr_model is None:
        try:
            ocr_model = PaddleOCR(
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
                text_rec_score_thresh = 0.8,
            )
            ocr_model1 = PaddleOCR(
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
                text_rec_score_thresh = 0.3,
            )
            print("OCR model loaded.")
        except Exception as e:
            print(f"Error loading OCR model: {e}")

@app.on_event("startup")
async def startup_event():
    load_models()

@app.get("/")
async def read_index():
    return FileResponse("static/index.html")

@app.post("/api/upload")
async def upload_image(file: UploadFile = File(...)):
    try:
        # Read file content
        contents = await file.read()
        
        filename_lower = file.filename.lower()
        if filename_lower.endswith(".vsd") or filename_lower.endswith(".vsdx"):
            file_ext = os.path.splitext(file.filename)[1].lower()
            base_id = str(uuid.uuid4())
            filename = f"{base_id}{file_ext}"
            file_path = os.path.join("static/uploads", filename)
            
            with open(file_path, "wb") as f:
                f.write(contents)
                
            try:
                import jpype
                if not jpype.isJVMStarted():
                    jpype.startJVM()
                from asposediagram.api import Diagram
                diagram = Diagram(file_path)
                pages = []
                for i in range(diagram.getPages().getCount()):
                    page = diagram.getPages().getPage(i)
                    w = page.getPageSheet().getPageProps().getPageWidth().getValue() * 96
                    h = page.getPageSheet().getPageProps().getPageHeight().getValue() * 96
                    pages.append({
                        "image_id": f"{base_id}---{i}",
                        "image_url": "",
                        "filename": filename,
                        "width": w,
                        "height": h,
                        "is_vsd": True
                    })
                return {
                    "success": True,
                    "is_vsd": True,
                    "image_id": pages[0]["image_id"],
                    "image_url": "",
                    "filename": filename,
                    "width": pages[0]["width"],
                    "height": pages[0]["height"],
                    "pages": pages
                }
            except Exception as e:
                print(f"Error reading VSD pages: {e}")
                # Fallback to single page
                return {
                    "success": True,
                    "is_vsd": True,
                    "image_id": base_id,
                    "image_url": "", # VSD doesn't have an image preview natively yet
                    "filename": filename,
                    "width": 800,
                    "height": 600,
                    "pages": [{
                        "image_id": base_id,
                        "image_url": "",
                        "filename": filename,
                        "width": 800,
                        "height": 600,
                        "is_vsd": True
                    }]
                }

        # Try to process image (Convert to B&W)
        try:
            pages = []
            if filename_lower.endswith(".pdf"):
                # Open PDF from bytes
                with fitz.open(stream=contents, filetype="pdf") as doc:
                    if len(doc) == 0:
                        raise ValueError("Empty PDF file")
                    
                    for page_idx in range(len(doc)):
                        page = doc[page_idx]
                        zoom = 300 / 72  # 72 is default PDF DPI
                        mat = fitz.Matrix(zoom, zoom)
                        pix = page.get_pixmap(matrix=mat)
                        
                        # Convert to PIL Image
                        mode = "RGBA" if pix.alpha else "RGB"
                        img = Image.frombytes(mode, [pix.width, pix.height], pix.samples)
                        pages.append(img)
            else:
                pages = [Image.open(io.BytesIO(contents))]
            
            page_results = []
            for img in pages:
                # Save Original Image first (for detection algorithm)
                # We save it as PNG to ensure quality
                image_id = str(uuid.uuid4())
                original_filename = f"{image_id}_original.png"
                original_path = os.path.join("static/uploads", original_filename)
                img.save(original_path, "PNG")

                # Convert to binary (Black and White) for Frontend Display
                img_gray = img.convert("L")
                threshold = 200
                img_bw = img_gray.point(lambda x: 255 if x > threshold else 0, '1')
                
                # Save as PNG to ensure lossless B&W
                filename = f"{image_id}.png"
                file_path = os.path.join("static/uploads", filename)
                
                img_bw.save(file_path, "PNG")
                
                width, height = img_bw.size
                page_results.append({
                    "image_id": image_id,
                    "image_url": f"/static/uploads/{filename}",
                    "filename": filename,
                    "width": width,
                    "height": height
                })
            
            return {
                "success": True,
                "image_id": page_results[0]["image_id"],
                "image_url": page_results[0]["image_url"],
                "filename": page_results[0]["filename"],
                "width": page_results[0]["width"],
                "height": page_results[0]["height"],
                "pages": page_results
            }
            
        except Exception as e:
            print(f"Image processing failed, falling back to original: {e}")
            # Fallback: Save original file (only for single image)
            file_ext = os.path.splitext(file.filename)[1]
            image_id = str(uuid.uuid4())
            filename = f"{image_id}{file_ext}"
            file_path = os.path.join("static/uploads", filename)
            
            with open(file_path, "wb") as f:
                f.write(contents)
                
            width, height = 0, 0
            try:
                with Image.open(file_path) as img:
                    width, height = img.size
            except:
                pass

            return {
                "success": True,
                "image_id": image_id,
                "image_url": f"/static/uploads/{filename}",
                "filename": filename,
                "width": width,
                "height": height,
                "pages": [{
                    "image_id": image_id,
                    "image_url": f"/static/uploads/{filename}",
                    "filename": filename,
                    "width": width,
                    "height": height
                }]
            }
    except Exception as e:
        return {"success": False, "message": str(e)}

@app.post("api/save_boxes")
async def save_boxes(request: Request):
    data = await request.json()
    new_boxes = data.get("boxes", [])
    
    # Update global state
    state.boxes = new_boxes
    
    return {"success": True, "message": "Boxes updated", "boxes": state.boxes}

@app.get("api/boxes")
async def get_boxes():
    return {"boxes": state.boxes, "lines": state.lines, "texts": state.texts}

def _find_file_for_image_id(image_id: str) -> str:
    upload_dir = "static/uploads"
    original_filename = f"{image_id}_original.png"
    original_path = os.path.join(upload_dir, original_filename)
    if os.path.exists(original_path):
        return original_path
    files = [f for f in os.listdir(upload_dir) if f.startswith(image_id) and not f.endswith("_original.png")]
    if files:
        return os.path.join(upload_dir, files[0])
    return ""

def _process_detection_for_path(file_path: str) -> Dict[str, Any]:
    image = Image.open(file_path).convert("RGB")
    image_np = np.array(image)
    r, g, b = cv2.split(image_np)
    red_condition = (r > 200) & (g < 250) & (b < 250)
    image_np[red_condition] = [255, 255, 255]

    det_results = None
    det_results1 = None
    if detection_model:
        from sahi.predict import get_sliced_prediction
        with _detection_lock:
            det_results = get_sliced_prediction(
                image_np,
                detection_model,
                slice_height=960,
                slice_width=960,
                overlap_height_ratio=0.4,
                overlap_width_ratio=0.4
            )
            if detection_model1:
                det_results1 = get_sliced_prediction(
                    image_np,
                    detection_model1,
                    slice_height=960,
                    slice_width=960,
                    overlap_height_ratio=0.4,
                    overlap_width_ratio=0.4
                )
        det_results = advanced_nms(
            det_results,
            iou_threshold=0.15,
            score_threshold=0.5,
            per_class_nms=False
        )
        if det_results1:
            det_results1 = advanced_nms(
                det_results1,
                iou_threshold=0.15,
                score_threshold=0.5,
                per_class_nms=False
            )

    ocr_data = []  # (box_points, text, rotation)
    if det_results1 is not None:
        for object_prediction in det_results1.object_prediction_list:
            bbox = object_prediction.bbox
            x1, y1, x2, y2 = int(bbox.minx), int(bbox.miny), int(bbox.maxx), int(bbox.maxy)
            h, w = image_np.shape[:2]
            x1, x2 = max(0, x1), min(w, x2)
            y1, y2 = max(0, y1), min(h, y2)
            if ocr_model1:
                crop = image_np[(y1-4):(y2+4), (x1-4):(x2+4)].copy()
                if crop.size > 0:
                    rotated_crop = cv2.rotate(crop, cv2.ROTATE_90_CLOCKWISE)
                    with _ocr_lock:
                        crop_res = ocr_model1.predict(rotated_crop)
                    if crop_res and crop_res[0]:
                        texts = crop_res[0].get("rec_texts", [])
                        original_box = [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]
                        if len(texts) >= 1:
                            ocr_data.append((original_box, texts[0], -90))
            image_np[y1:y2, x1:(x2-6), :] = 255

    if det_results:
        for object_prediction in det_results.object_prediction_list:
            category = object_prediction.category.name
            bbox = [object_prediction.bbox.minx, object_prediction.bbox.miny, object_prediction.bbox.maxx, object_prediction.bbox.maxy]
            x1, y1, x2, y2 = bbox
            if category == "Shield Ground":
                image_np[int(y1):int(y2), int(x1):int(x2), :] = 255

    det1_boxes = []
    det2_boxes = []
    if det_results1:
        for object_prediction in det_results1.object_prediction_list:
            bbox = object_prediction.bbox
            x1, y1, x2, y2 = int(bbox.minx), int(bbox.miny), int(bbox.maxx), int(bbox.maxy)
            h, w = image_np.shape[:2]
            x1, x2 = max(0, x1), min(w, x2)
            y1, y2 = max(0, y1), min(h, y2)
            det1_boxes.append([x1, y1, x2, y2])
            det2_boxes.append([x1, y1, x2+4, y2])

    ocr_results = []
    if ocr_model:
        image_for_ocr = image_np.copy()
        for box in det1_boxes:
            x1, y1, x2, y2 = box
            image_for_ocr[y1:y2, x1:x2, :] = 255
        with _ocr_lock:
            ocr_results = ocr_model.predict(image_for_ocr)

    if ocr_results and ocr_results[0]:
        res = ocr_results[0]
        if isinstance(res, dict) and "rec_polys" in res:
            polys = res.get("rec_polys", [])
            texts = res.get("rec_texts", [])
            orientation = res.get("textline_orientation_angles", [])
            if len(polys) == len(texts):
                if len(orientation) != len(polys):
                    orientation = [0] * len(polys)
                for p, t, r in zip(polys, texts, orientation):
                    ocr_data.append((p, t, 0))
        elif isinstance(res, list):
            for item in res:
                if isinstance(item, list) and len(item) >= 2:
                    box = item[0]
                    text_obj = item[1]
                    if isinstance(text_obj, (list, tuple)) and len(text_obj) > 0:
                        ocr_data.append((box, text_obj[0], 0))

    text_elements = []
    for ocr_box, text, rotation in ocr_data:
        xs = [p[0] for p in ocr_box]
        ys = [p[1] for p in ocr_box]
        x_min, x_max = min(xs), max(xs)
        y_min, y_max = min(ys), max(ys)
        w_box = x_max - x_min
        h_box = y_max - y_min
        char_count_cn = len(re.findall(r'[\u4e00-\u9fff]', text))
        char_count_en = len(text) - char_count_cn
        total_em = char_count_cn + char_count_en * 0.6
        if total_em < 0.1:
            total_em = 1
        is_vertical = (rotation != 0) or (h_box > w_box * 1.5 and total_em > 1.5)
        if is_vertical:
            if rotation == 0:
                rotation = 90
            w_new = h_box
            h_new = w_box
            x_new = (x_min + w_box / 2) - w_new / 2
            y_new = (y_min + h_box / 2) - h_new / 2
            fs_w = w_new / total_em * 0.95
            fs_h = h_new * 0.85
            fontSize = min(fs_w, fs_h)
        else:
            w_new = w_box
            h_new = h_box
            x_new = x_min
            y_new = y_min
            fs_w = w_new / total_em * 0.95
            fs_h = h_new * 0.85
            fontSize = min(fs_w, fs_h)
        fontSize = max(8, fontSize)
        text_elements.append({
            "id": str(uuid.uuid4()),
            "type": "Text",
            "text": text,
            "x": float(x_new),
            "y": float(y_new),
            "width": float(w_new),
            "height": float(h_new),
            "fontSize": fontSize,
            "fill": "black",
            "rotation": rotation
        })

    detection_boxes = []
    anno_list = []
    if det_results:
        for object_prediction in det_results.object_prediction_list:
            category = object_prediction.category.name
            bbox = [object_prediction.bbox.minx, object_prediction.bbox.miny, object_prediction.bbox.maxx, object_prediction.bbox.maxy]
            score = object_prediction.score.value
            matched_text = None
            min_score = float('inf')
            best_match = None
            temp_match = None
            b_x1, b_y1, b_x2, b_y2 = bbox
            b_cx = (b_x1 + b_x2) / 2
            b_cy = (b_y1 + b_y2) / 2
            for ocr_box, text, _ in ocr_data:
                if re.search(r'[\u4e00-\u9fff]', text):
                    continue
                ox = sum(p[0] for p in ocr_box) / 4
                oy = sum(p[1] for p in ocr_box) / 4
                dx = max(b_x1 - ox, 0, ox - b_x2)
                dy = max(b_y1 - oy, 0, oy - b_y2)
                dist_edge = math.hypot(dx, dy)
                dist_center = math.hypot(b_cx - ox, b_cy - oy)
                if dist_edge == 0 and not best_match:
                    best_match = text
                    continue
                elif dist_edge == 0 and best_match:
                    best_match += text
                    continue
                score_c = dist_edge * 5 + dist_center * 0.1
                if dist_edge < 60 and score_c < min_score:
                    min_score = score_c
                    temp_match = text
            if not best_match:
                best_match = temp_match
            if best_match:
                matched_text = best_match
            anno_list.append({
                "bbox": bbox,
                "catgory": category,
                "category_id": object_prediction.category.id,
                "score": score
            })
            detection_boxes.append({
                "id": str(uuid.uuid4()),
                "category": category,
                "score": float(score),
                "bbox": [float(x) for x in bbox],
                "color": CATEGORY_COLORS.get(category, '#808080'),
                "ocr_text": matched_text
            })

    img_cv = cv2.cvtColor(image_np, cv2.COLOR_RGB2BGR)
    ocr_list = []
    if ocr_results and ocr_results[0]:
        res = ocr_results[0]
        polys_to_mask = []
        if isinstance(res, dict) and "rec_polys" in res:
            polys_to_mask = res["rec_polys"]
        elif isinstance(res, list):
            polys_to_mask = [item[0] for item in res if isinstance(item, list) and len(item) >= 1]
        for det in polys_to_mask:
            xs = [p[0] for p in det]
            ys = [p[1] for p in det]
            x1, y1 = min(xs) + 4, min(ys) + 4
            x2, y2 = max(xs) - 4, max(ys) - 4
            x1 = max(0, min(x1, img_cv.shape[1]))
            y1 = max(0, min(y1, img_cv.shape[0]))
            x2 = max(0, min(x2, img_cv.shape[1]))
            y2 = max(0, min(y2, img_cv.shape[0]))
            img_cv[int(y1):int(y2), int(x1):int(x2), :] = 255
            ocr_list.append([x1 - 4, y1 - 4, x2 + 5, y2 + 5])

    final_lines = detect_lines_logic(img_cv, anno_list, ocr_list, det2_boxes)
    lines_data = []
    for line in final_lines:
        lines_data.append({
            "id": str(uuid.uuid4()),
            "points": [float(x) for x in line],
            "color": "#FF0000",
            "thickness": 2
        })

    return {
        "detection_boxes": detection_boxes,
        "lines": lines_data,
        "texts": text_elements
    }

def detect_lines_logic(image, anno_list, ocr_list, det1_boxes=None):
    # LSD Line Detection Logic adapted from ttt.py
    tmp = image.copy()
    
    # Mask out detected objects
    for anno in anno_list:
        bbox = anno["bbox"]
        x1, y1, x2, y2 = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
        # Ensure coordinates are within bounds
        h, w = tmp.shape[:2]
        x1, x2 = max(0, x1), min(w, x2)
        y1, y2 = max(0, y1), min(h, y2)
        tmp[y1:y2, x1:x2, :] = 255

    
    gray = cv2.cvtColor(tmp, cv2.COLOR_BGR2GRAY)
    
    # Use adaptive thresholding instead of global threshold to preserve non-white colors (light lines) better
    # and handle uneven lighting.
    # Block Size: 15 (neighborhood size), C: 10 (constant subtracted from mean)
    # img_thresh = cv2.adaptiveThreshold(
    #     gray, 
    #     255, 
    #     cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
    #     cv2.THRESH_BINARY_INV, 
    #     15, 
    #     10
    # )
    gray = cv2.blur(gray, (3, 3))
    cv2.imwrite("gray.jpg",gray)

    _, img_thresh = cv2.threshold(gray, 220, 255, cv2.THRESH_BINARY_INV)
    
    cv2.imwrite("img_thresh.jpg",img_thresh)
    
    skeleton = cv2.ximgproc.thinning(img_thresh, cv2.ximgproc.THINNING_ZHANGSUEN)
    cv2.imwrite("skeleton.jpg",skeleton)
    lsd = cv2.createLineSegmentDetector(0, quant=0.5,scale=2)
    lines = lsd.detect(skeleton)[0]

    white = create_white_canvas(tmp.shape[1],tmp.shape[0])
    for line in lines:
        x1, y1, x2, y2 = map(int, line[0])
        # 绘制线段，颜色为红色，线宽为2
        cv2.line(white, (x1, y1), (x2, y2), (0, 0, 255), 2)
    cv2.imwrite("lines1.jpg", white)

    if lines is None:
        return []
        
    line_hor = []
    line_ver = []
    tilt = []

    for line in lines:
        x1, y1, x2, y2 = int(line[0][0]), int(line[0][1]), int(line[0][2]), int(line[0][3])
        angle = math.atan2(y2-y1, x2-x1) * 180/math.pi
        
        # Horizontal
        if (angle >= -10 and angle <= 10) or (angle >= 350 and angle <= 370) or (angle >= 170 and angle <= 190) or (angle >= -190 and angle <= -170):
            if x1 > x2:
                line_hor.append([x2, y1, x1, y2])
            else:
                line_hor.append([x1, y1, x2, y2])
        # Vertical
        elif (angle >= 80 and angle <= 100) or (angle >= -100 and angle <= -80) or (angle >= 260 and angle <= 280) or (angle >= -280 and angle <= -260):
            if y1 > y2:
                line_ver.append([x1, y2, x2, y1])
            else:
                line_ver.append([x1, y1, x2, y2])
        else:
            if x1 > x2:
                tilt.append([x2, y2, x1, y1])
            else:
                tilt.append([x1, y1, x2, y2])
                
    wwwwww = create_white_canvas(tmp.shape[1],tmp.shape[0])
    for line in tilt:
        x1, y1, x2, y2 = map(int, line)
        # 绘制线段，颜色为红色，线宽为2
        cv2.line(wwwwww, (x1, y1), (x2, y2), (0, 0,255), 1)
    cv2.imwrite("tilt.jpg",wwwwww)

    # Filter and merge lines
    tilt = filter_line_tilt(tilt)

    sort_line_hor = sorted(line_hor, key=lambda x: x[1])
    sort_line_ver = sorted(line_ver, key=lambda x: x[0])
    w = create_white_canvas(tmp.shape[1],tmp.shape[0])

    for line in sort_line_hor:
        x1, y1, x2, y2 = map(int, line)
        # 绘制线段，颜色为红色，线宽为2
        cv2.line(w, (x1, y1), (x2, y2), (0, 0,255), 1)

    for line in sort_line_ver:
        x1, y1, x2, y2 = map(int, line)
        # 绘制线段，颜色为红色，线宽为2
        cv2.line(w, (x1, y1), (x2, y2), (0, 255, 0), 1)

    cv2.imwrite("filter_image.jpg",w)

    sort_line_hor, sort_line_ver = break_cross_and_t_junctions_strict(sort_line_hor, sort_line_ver,break_distance=0)

    final_list_hor = filter_line_hor(sort_line_hor)
    final_list_ver = filter_line_ver(sort_line_ver)

    w3 = create_white_canvas(tmp.shape[1],tmp.shape[0])

    for line in final_list_hor:
        x1, y1, x2, y2 = map(int, line)
        # 绘制线段，颜色为红色，线宽为2
        cv2.line(w3, (x1, y1), (x2, y2), (0, 0,255), 1)

    for line in final_list_ver:
        x1, y1, x2, y2 = map(int, line)
        # 绘制线段，颜色为红色，线宽为2
        cv2.line(w3, (x1, y1), (x2, y2), (0, 255, 0), 1)

    cv2.imwrite("filter_image1.jpg",w3)

    while True:
        final_list_hor,count = concat_lines_hor(final_list_hor)
        final_list_ver,count1 = concat_lines_ver(final_list_ver)
        if count == 0 and count1 == 0:
            break

    w1 = create_white_canvas(tmp.shape[1],tmp.shape[0])

    for line in final_list_hor:
        x1, y1, x2, y2 = map(int, line)
        # 绘制线段，颜色为红色，线宽为2
        cv2.line(w1, (x1, y1), (x2, y2), (0, 0,255), 1)

    for line in final_list_ver:
        x1, y1, x2, y2 = map(int, line)
        # 绘制线段，颜色为红色，线宽为2
        cv2.line(w1, (x1, y1), (x2, y2), (0, 255, 0), 1)

    cv2.imwrite("filter_image2.jpg",w1)
    
    

    final_list_hor , final_list_ver = extend_lines_to_intersect(final_list_hor,final_list_ver)
    
    final_list_hor, final_list_ver = extend_lines_to_components(final_list_hor, final_list_ver, anno_list)
    # Filter lines inside OCR boxes and Component boxes
    # Combine OCR boxes and Component boxes for filtering
    filter_boxes = list(ocr_list)
    for anno in anno_list:
        filter_boxes.append(anno["bbox"])
    
    if det1_boxes:
        filter_boxes.extend(det1_boxes)

    final_list_hor = filter_inbbox_edges(final_list_hor, filter_boxes)
    final_list_ver = filter_inbbox_edges(final_list_ver, filter_boxes)
    tilt = filter_inbbox_edges(tilt, filter_boxes)
    
    final_list_hor, final_list_ver = break_cross_and_t_junctions_strict(final_list_hor, final_list_ver, break_distance=0)
    final_list_hor = filter_line_hor(final_list_hor)
    final_list_ver = filter_line_ver(final_list_ver)
    a_list = final_list_hor + final_list_ver

    #final_list_hor , final_list_ver = extend_lines_to_intersect(final_list_hor,final_list_ver)

    # Extend lines to components

    c_list = final_list_hor + final_list_ver
    # Filter tilt lines
    f_list = []
    for i in tilt:
        if point2point_tilt(i, a_list, anno_list):
            f_list.append(i)
    
    # res = []
    # for i in f_list + a_list:
    #     if point2point_tilt(i, f_list + a_list, anno_list):
    #         res.append(i)
    
    return c_list + f_list

def parse_vsd_for_canvas(file_path, page_index=0):
    try:
        import jpype
        if not jpype.isJVMStarted():
            jpype.startJVM()
            
        from asposediagram.api import Diagram, SaveFileFormat, License
        lic = License()
        if os.path.exists("./license/Aspose.DiagramforPythonviaJava.lic"):
            lic.setLicense("./license/Aspose.DiagramforPythonviaJava.lic")
            with open('./license/Aspose.DiagramforPythonviaJava.lic', 'rb') as f:
                lic.setLicense(f.read())
        
        diagram = Diagram(file_path)
        
        # Ensure page_index is within bounds
        if page_index < 0 or page_index >= diagram.getPages().getCount():
            page_index = 0
            
        page = diagram.getPages().getPage(page_index)
        page_width_inch = page.getPageSheet().getPageProps().getPageWidth().getValue()
        page_height_inch = page.getPageSheet().getPageProps().getPageHeight().getValue()
        
        # Check scaling
        page_scale = page.getPageSheet().getPageProps().getPageScale().getValue()
        drawing_scale = page.getPageSheet().getPageProps().getDrawingScale().getValue()
        
        # Calculate real scale factor.
        # Often Visio is set to metrics like 1 mm = 1 mm (scale = 1),
        # but sometimes it's 1:1 in metric which translates to 0.03937 inches.
        # The true multiplier to get from Visio's internal inches to "real world" inches is:
        scale_multiplier = drawing_scale / page_scale if page_scale > 0 else 1.0
        
        # Visio internal units are inches. We map 1 internal inch to 96 pixels.
        # To respect the user's drawing scale, we multiply by scale_multiplier.
        dpi = 96 * scale_multiplier
        
        page_width_px = page_width_inch * dpi
        page_height_px = page_height_inch * dpi
        
        boxes = []
        lines = []
        texts = []
        
        import tempfile
        import re
        from asposediagram.api import SVGSaveOptions
        svg_opts = SVGSaveOptions()
        temp_dir = tempfile.gettempdir()

        def extract_custom_svg(shape, shape_id, w_px, h_px):
            try:
                temp_path = os.path.join(temp_dir, f"shape_{shape_id}.svg")
                shape.toSvg(temp_path, svg_opts)
                if os.path.exists(temp_path):
                    with open(temp_path, "r", encoding="utf-8") as f:
                        svg_content = f.read()
                    os.remove(temp_path)
                    # Strip xml declaration
                    svg_content = re.sub(r'<\?xml[^>]*\?>', '', svg_content).strip()
                    # Replace width and height with absolute pixel values
                    svg_content = re.sub(r'<svg([^>]*)width="[^"]+"', rf'<svg\1width="{w_px}px"', svg_content, count=1)
                    svg_content = re.sub(r'<svg([^>]*)height="[^"]+"', rf'<svg\1height="{h_px}px"', svg_content, count=1)
                    # Add preserveAspectRatio="none" to ensure it stretches to fit the box perfectly
                    if 'preserveAspectRatio' not in svg_content:
                        svg_content = svg_content.replace('<svg ', '<svg preserveAspectRatio="none" ', 1)
                    return svg_content
            except Exception as e:
                print(f"Error extracting SVG for shape: {e}")
            return None
        
        def process_shapes(shapes_collection, offset_x=0, offset_y=0):
            for shape in shapes_collection:
                pin_x = shape.getXForm().getPinX().getValue() * dpi
                pin_y = shape.getXForm().getPinY().getValue() * dpi
                loc_pin_x = shape.getXForm().getLocPinX().getValue() * dpi
                loc_pin_y = shape.getXForm().getLocPinY().getValue() * dpi
                width = shape.getXForm().getWidth().getValue() * dpi
                height = shape.getXForm().getHeight().getValue() * dpi
                
                # Calculate local bounding box (bottom-up)
                local_left = pin_x - loc_pin_x
                local_bottom = pin_y - loc_pin_y
                
                # Absolute bounding box
                abs_left = offset_x + local_left
                abs_bottom = offset_y + local_bottom
                abs_right = abs_left + width
                abs_top = abs_bottom + height
                
                # Convert to canvas coordinates (top-down)
                x1 = abs_left
                y1 = page_height_px - abs_top
                x2 = abs_right
                y2 = page_height_px - abs_bottom
                
                # Handle negative dimensions safely
                x_min, x_max = min(x1, x2), max(x1, x2)
                y_min, y_max = min(y1, y2), max(y1, y2)
                w_abs, h_abs = x_max - x_min, y_max - y_min
                
                import math
                if math.isnan(x_min) or math.isinf(x_min): x_min = 0
                if math.isnan(y_min) or math.isinf(y_min): y_min = 0
                if math.isnan(x_max) or math.isinf(x_max): x_max = 0
                if math.isnan(y_max) or math.isinf(y_max): y_max = 0
                if math.isnan(w_abs) or math.isinf(w_abs): w_abs = 0
                if math.isnan(h_abs) or math.isinf(h_abs): h_abs = 0
                
                is_1d = shape.getOneD()
                master = shape.getMaster()
                has_children = shape.getShapes() and shape.getShapes().getCount() > 0
                
                text_val = ""
                if hasattr(shape, "getText") and shape.getText() and shape.getText().getValue() and shape.getText().getValue().getText():
                    text_val = str(shape.getText().getValue().getText()).strip()
                elif hasattr(shape, "getPureText") and shape.getPureText():
                    text_val = str(shape.getPureText()).strip()
                    
                # Clean system generated tags from text like <cp IX='0'/>
                if text_val:
                    import re
                    text_val = re.sub(r"<[a-zA-Z]+[^>]*/>", "", text_val).strip()
                    text_val = text_val.replace("\n", " ").strip()
                
                # Check for line/fill colors to filter out generic layout boxes
                is_layout_box = False
                
                # Check Line Color
                if hasattr(shape, "getLine") and shape.getLine() and shape.getLine().getLineColor() and shape.getLine().getLineColor().getValue():
                    line_color = str(shape.getLine().getLineColor().getValue()).lower()
                    if line_color == "#ff0000" or line_color == "#0000ff": # Often Red/Blue are used for internal layout frames
                        is_layout_box = True
                        
                # Check Fill Color (light blue or blue)
                if hasattr(shape, "getFill") and shape.getFill() and shape.getFill().getFillForegnd() and shape.getFill().getFillForegnd().getValue():
                    fill_color = str(shape.getFill().getFillForegnd().getValue()).lower()
                    # Common blue / light blue hex values or keywords
                    if fill_color in ["#0000ff", "#add8e6", "#87cefa", "#87ceeb", "#00bfff"]:
                        is_layout_box = True
                        
                # Further heuristic: If it has no master, is named Sheet.X, has no text, and is just a box, skip it
                if not master and not has_children and not is_1d:
                    if is_layout_box:
                        if text_val and w_abs > 0 and h_abs > 0:
                            texts.append({
                                "id": str(uuid.uuid4()),
                                "text": text_val,
                                "x": x_min,
                                "y": y_min,
                                "width": w_abs,
                                "height": h_abs,
                                "rotation": 0
                            })
                        continue
                    
                if is_1d:
                    # Lines can be nested, calculate absolute Begin and End
                    begin_x = shape.getXForm1D().getBeginX().getValue() * dpi
                    begin_y = shape.getXForm1D().getBeginY().getValue() * dpi
                    end_x = shape.getXForm1D().getEndX().getValue() * dpi
                    end_y = shape.getXForm1D().getEndY().getValue() * dpi
                    
                    abs_begin_x = offset_x + begin_x
                    abs_begin_y = offset_y + begin_y
                    abs_end_x = offset_x + end_x
                    abs_end_y = offset_y + end_y
                    
                    pts = []
                    import math
                    try:
                        geoms = shape.getGeoms()
                        if geoms.getCount() > 0:
                            coords = geoms.get(0).getCoordinateCol()
                            for i in range(coords.getCount()):
                                c = coords.get(i)
                                if hasattr(c, "getX") and hasattr(c, "getY"):
                                    cx = c.getX().getValue() * dpi
                                    cy = c.getY().getValue() * dpi
                                    
                                    # Handle NaN or Infinity values that break JSON
                                    if math.isnan(cx) or math.isinf(cx) or math.isnan(cy) or math.isinf(cy):
                                        continue
                                        
                                    # Convert local to absolute
                                    abs_x = offset_x + local_left + cx
                                    abs_y = offset_y + local_bottom + cy
                                    pts.extend([abs_x, page_height_px - abs_y])
                    except Exception as e:
                        pass
                    
                    # Validate Begin/End points as well
                    if math.isnan(abs_begin_x) or math.isinf(abs_begin_x): abs_begin_x = 0
                    if math.isnan(abs_begin_y) or math.isinf(abs_begin_y): abs_begin_y = 0
                    if math.isnan(abs_end_x) or math.isinf(abs_end_x): abs_end_x = 0
                    if math.isnan(abs_end_y) or math.isinf(abs_end_y): abs_end_y = 0
                    
                    if len(pts) >= 4:
                        final_points = pts
                    else:
                        final_points = [
                            abs_begin_x, 
                            page_height_px - abs_begin_y, 
                            abs_end_x, 
                            page_height_px - abs_end_y
                        ]
                    
                    lines.append({
                        "id": str(uuid.uuid4()),
                        "points": final_points
                    })
                    
                    # If the line has text attached to it, extract it as a text node
                    if text_val:
                        # Try to get text position from TextXForm, fallback to midpoint
                        tx, ty, tw, th = 0, 0, 0, 0
                        try:
                            if shape.getTextXForm():
                                txt_pin_x = shape.getTextXForm().getTxtPinX().getValue() * dpi
                                txt_pin_y = shape.getTextXForm().getTxtPinY().getValue() * dpi
                                tw = shape.getTextXForm().getTxtWidth().getValue() * dpi
                                th = shape.getTextXForm().getTxtHeight().getValue() * dpi
                                txt_loc_pin_x = shape.getTextXForm().getTxtLocPinX().getValue() * dpi
                                txt_loc_pin_y = shape.getTextXForm().getTxtLocPinY().getValue() * dpi
                                
                                tx = offset_x + local_left + txt_pin_x - txt_loc_pin_x
                                ty = offset_y + local_bottom + txt_pin_y - txt_loc_pin_y
                                ty = page_height_px - (ty + th)
                        except Exception:
                            pass
                            
                        if tw <= 0 or th <= 0:
                            # Fallback to midpoint of line
                            tx = (abs_begin_x + abs_end_x) / 2
                            ty = page_height_px - ((abs_begin_y + abs_end_y) / 2)
                            tw, th = 100, 20
                            tx -= 50
                            ty -= 10
                            
                        texts.append({
                            "id": str(uuid.uuid4()),
                            "text": text_val,
                            "x": tx,
                            "y": ty,
                            "width": tw,
                            "height": th,
                            "rotation": 0
                        })
                elif master:
                    # It's a component instance
                    category = str(master.getName()) if master.getName() else "Unknown"
                    if "." in category:
                        category = category.split(".")[0]
                        
                    # Filter out generic Visio backgrounds/frames
                    if "DIN" in category or "Landscape" in category or "Portrait" in category or "Frame" in category:
                        # Extract texts from these frames instead of dropping them completely
                        if text_val and w_abs > 0 and h_abs > 0:
                            texts.append({
                                "id": str(uuid.uuid4()),
                                "text": text_val,
                                "x": x_min,
                                "y": y_min,
                                "width": w_abs,
                                "height": h_abs,
                                "rotation": 0
                            })
                        continue
                        
                    box_id = str(uuid.uuid4())
                    custom_svg = extract_custom_svg(shape, box_id, w_abs, h_abs)
                        
                    boxes.append({
                        "id": box_id,
                        "category": category,
                        "score": 1.0,
                        "bbox": [x_min, y_min, x_max, y_max],
                        "color": CATEGORY_COLORS.get(category, '#808080'),
                        "ocr_text": text_val,
                        "custom_svg": custom_svg
                    })
                elif has_children:
                    # It's a generic group without a master, recurse into it
                    process_shapes(shape.getShapes(), offset_x=abs_left, offset_y=abs_bottom)
                    
                    # If the group itself has text, add it
                    if text_val and w_abs > 0 and h_abs > 0:
                        texts.append({
                            "id": str(uuid.uuid4()),
                            "text": text_val,
                            "x": x_min,
                            "y": y_min,
                            "width": w_abs,
                            "height": h_abs,
                            "rotation": 0
                        })
                else:
                    # No master, no children, not 1D -> Generic shape (Rectangle or Text)
                    category = str(shape.getName()) if shape.getName() else "Unknown"
                    is_text_shape = False
                    if text_val:
                        if "Sheet" in category or "Text" in category or category == "Unknown":
                            is_text_shape = True
                        # If there is no line and no fill, it's almost certainly just text
                        has_line = hasattr(shape, "getLine") and shape.getLine() and shape.getLine().getLinePattern() and shape.getLine().getLinePattern().getValue() != 0
                        has_fill = hasattr(shape, "getFill") and shape.getFill() and shape.getFill().getFillPattern() and shape.getFill().getFillPattern().getValue() != 0
                        if not has_line and not has_fill:
                            is_text_shape = True
                    
                    if is_text_shape and w_abs > 0 and h_abs > 0:
                        texts.append({
                            "id": str(uuid.uuid4()),
                            "text": text_val,
                            "x": x_min,
                            "y": y_min,
                            "width": w_abs,
                            "height": h_abs,
                            "rotation": 0
                        })
                    elif w_abs > 0 and h_abs > 0:
                        if "." in category:
                            category = category.split(".")[0]
                        
                        box_id = str(uuid.uuid4())
                        custom_svg = extract_custom_svg(shape, box_id, w_abs, h_abs)
                            
                        boxes.append({
                            "id": box_id,
                            "category": category,
                            "score": 1.0,
                            "bbox": [x_min, y_min, x_max, y_max],
                            "color": CATEGORY_COLORS.get(category, '#808080'),
                            "ocr_text": text_val,
                            "custom_svg": custom_svg
                        })

        process_shapes(page.getShapes())
        
        return {
            "success": True,
            "result": {
                "detection_boxes": boxes,
                "lines": lines,
                "texts": texts,
                "page_width": page_width_px,
                "page_height": page_height_px
            }
        }
    except Exception as e:
        print(f"Error parsing VSD: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "message": str(e)}

@app.post("/api/detect/{image_id}")
async def detect_image_endpoint(image_id: str):
    try:
        # Check if it's a multi-page request
        page_index = 0
        search_id = image_id
        if "---" in image_id:
            parts = image_id.split("---")
            search_id = parts[0]
            if len(parts) > 1 and parts[1].isdigit():
                page_index = int(parts[1])

        # Find file
        upload_dir = "static/uploads"
        
        # Check for VSD/VSDX files
        vsd_files = [f for f in os.listdir(upload_dir) if f.startswith(search_id) and (f.lower().endswith(".vsd") or f.lower().endswith(".vsdx"))]
        if vsd_files:
            file_path = os.path.join(upload_dir, vsd_files[0])
            print(f"Parsing VSD/VSDX directly for detection: {file_path}, page: {page_index}")
            return parse_vsd_for_canvas(file_path, page_index)

        # Priority 1: Check for original image (created by new upload logic)
        original_filename = f"{image_id}_original.png"
        original_path = os.path.join(upload_dir, original_filename)
        
        if os.path.exists(original_path):
             file_path = original_path
             print(f"Using Original Image for detection: {file_path}")
        else:
             # Priority 2: Fallback to standard image (legacy or direct upload)
             # Search for files starting with image_id
             files = [f for f in os.listdir(upload_dir) if f.startswith(image_id) and not f.endswith("_original.png")]
             if not files:
                 return {"success": False, "message": "Image not found"}
             file_path = os.path.join(upload_dir, files[0])
             print(f"Using Standard/Binarized Image for detection: {file_path}")

        state.current_image_path = file_path # Update current image path
        image = Image.open(file_path).convert("RGB") # Ensure RGB
        image_np = np.array(image)
        r, g, b = cv2.split(image_np)

        # 红色条件：R > 100 且 G < 100 且 B < 100
        red_condition = (r > 200) & (g < 250) & (b < 250)
        red_mask = red_condition.astype(np.uint8) * 255

        # 将红色区域设为白色
        image_np[red_condition] = [255, 255, 255]



        # 1. Object Detection
        det_results = None
        if detection_model:
            det_results = get_sliced_prediction(
                image_np,
                detection_model,
                slice_height=960,
                slice_width=960,
                overlap_height_ratio=0.4,
                overlap_width_ratio=0.4
            )
            det_results1 = None
            if detection_model1:
                det_results1 = get_sliced_prediction(
                    image_np,
                    detection_model1,
                    slice_height=960,
                    slice_width=960,
                    overlap_height_ratio=0.4,
                    overlap_width_ratio=0.4
                )
            
            # NMS
            det_results = advanced_nms(
                det_results,
                iou_threshold=0.15,
                score_threshold=0.5,
                per_class_nms=False
            )
            
            if det_results1:
                det_results1 = advanced_nms(
                    det_results1,
                    iou_threshold=0.15,
                    score_threshold=0.5,
                    per_class_nms=False
                )

            # Initialize ocr_data to collect results from both det_results1 (rotated) and general OCR
            # Structure: (box_points, text, rotation)
            ocr_data = []

            # Mask out areas detected by detection_model1 (det_results1)
            # These areas will be set to white in the image to prevent Line and OCR detection
            # MODIFIED: Use copy for OCR masking to preserve image_np for lines
            if det_results1:
                for index,object_prediction in enumerate(det_results1.object_prediction_list):
                    bbox = object_prediction.bbox
                    x1, y1, x2, y2 = int(bbox.minx), int(bbox.miny), int(bbox.maxx), int(bbox.maxy)
                    
                    # Ensure coordinates are within bounds
                    h, w = image_np.shape[:2]
                    x1, x2 = max(0, x1), min(w, x2)
                    y1, y2 = max(0, y1), min(h, y2)
                    
                    # Special handling for det_results1: Vertical Text
                    # 1. Crop & Rotate & OCR
                    if ocr_model1:
                        crop = image_np[(y1-4):(y2+4), (x1- 4):(x2+4)].copy()
                        if crop.size > 0:
                            # 2. Rotate 90 CW (Vertical to Horizontal)
                            rotated_crop = cv2.rotate(crop, cv2.ROTATE_90_CLOCKWISE)
                            cv2.imwrite(f"D:/dian_project/backend\output/rotated_{index}.jpg",rotated_crop)
                            # 3. OCR on rotated crop
                            crop_res = ocr_model1.predict(rotated_crop)
                            
                            if crop_res and crop_res[0]:
                                H_crop = crop.shape[0] # Source Height
                                res = crop_res[0]
                                texts = res.get("rec_texts", [])
                                # 4. Transform box back to original coordinates
                                # Inverse of 90 CW: x_src = y_dst, y_src = H_src - x_dst
                                original_box = [[x1,y1],[x2,y1],[x2,y2],[x1,y2]]
                                if len(texts)>=1:
                                    ocr_data.append((original_box, texts[0], -90))

                    # Fill with white (255, 255, 255)
                    image_np[y1:y2, x1:(x2-6), :] = 255

        else:
            print("Detection model not loaded, skipping detection")
        print(ocr_data)
        if det_results:
            for object_prediction in det_results.object_prediction_list:
                category = object_prediction.category.name
                bbox = [object_prediction.bbox.minx, object_prediction.bbox.miny, object_prediction.bbox.maxx, object_prediction.bbox.maxy]
                x1,y1,x2,y2 = bbox
                if category == "Shield Ground":
                    image_np[int(y1):int(y2), int(x1):int(x2), :] = 255
        # Prepare det1_boxes for OCR masking and Line filtering
        det1_boxes = []
        det2_boxes = []
        if 'det_results1' in locals() and det_results1:
            for object_prediction in det_results1.object_prediction_list:
                bbox = object_prediction.bbox
                x1, y1, x2, y2 = int(bbox.minx), int(bbox.miny), int(bbox.maxx), int(bbox.maxy)
                # Ensure coordinates are within bounds
                h, w = image_np.shape[:2]
                x1, x2 = max(0, x1), min(w, x2)
                y1, y2 = max(0, y1), min(h, y2)
                det1_boxes.append([x1, y1, x2, y2])
                det2_boxes.append([x1,y1,x2+4,y2])
                
        # 2. OCR (Optional, used for masking text)
        ocr_results = []
        if ocr_model:
            # Use masked image for OCR
            image_for_ocr = image_np.copy()
            
            for box in det1_boxes:
                x1, y1, x2, y2 = box
                image_for_ocr[y1:y2, x1:x2, :] = 255

            ocr_results = ocr_model.predict(image_for_ocr)
            
        # 3. Post Process
        anno_list = []
        detection_boxes = []
        text_elements = [] # New: Independent text elements for frontend
        
        # Helper to extract OCR data robustly
        if 'ocr_data' not in locals():
            ocr_data = [] # List of (box_points, text)
        if ocr_results and ocr_results[0]:
            res = ocr_results[0]
            if isinstance(res, dict) and "rec_polys" in res:
                # Custom format support
                polys = res.get("rec_polys", [])
                texts = res.get("rec_texts", [])
                orientation = res.get("textline_orientation_angles", [])
                if len(polys) == len(texts):
                    # Handle optional orientation
                    if len(orientation) != len(polys):
                        orientation = [0] * len(polys)
                    
                    for p, t , r in zip(polys, texts,orientation):
                        ocr_data.append((p, t, 0))
            elif isinstance(res, list):
                # Standard PaddleOCR format: [[box, (text, score)], ...]
                for item in res:
                    if isinstance(item, list) and len(item) >= 2:
                        box = item[0]
                        text_obj = item[1]
                        if isinstance(text_obj, (list, tuple)) and len(text_obj) > 0:
                            ocr_data.append((box, text_obj[0], 0))

        # Process OCR data for frontend display
        for ocr_box, text, rotation in ocr_data:
            # ocr_box is [[x1,y1], [x2,y1], [x2,y2], [x1,y2]]
            xs = [p[0] for p in ocr_box]
            ys = [p[1] for p in ocr_box]
            x_min, x_max = min(xs), max(xs)
            y_min, y_max = min(ys), max(ys)
            
            w = x_max - x_min
            h = y_max - y_min
            
            # Calculate optimal font size to fill the box
            # Count Chinese characters
            char_count_cn = len(re.findall(r'[\u4e00-\u9fff]', text))
            char_count_en = len(text) - char_count_cn
            
            # Approximate width in 'em' units: Chinese ~1em, English/Digit ~0.6em
            total_em = char_count_cn + char_count_en * 0.6
            if total_em < 0.1: total_em = 1

            # Determine orientation for font size calculation
            # Use rotation flag OR shape heuristic
            is_vertical = (rotation != 0) or (h > w * 1.5 and total_em > 1.5)

            if is_vertical:
                 if rotation == 0:
                     rotation = 90
                 
                 # Swap w and h for frontend, because frontend will rotate the element
                 w_new = h
                 h_new = w
                 
                 # Keep the center same
                 x_new = (x_min + w / 2) - w_new / 2
                 y_new = (y_min + h / 2) - h_new / 2
                 
                 # Horizontal text inside the rotated box:
                 fs_w = w_new / total_em * 0.95
                 fs_h = h_new * 0.85
                 fontSize = min(fs_w, fs_h)
            else:
                 w_new = w
                 h_new = h
                 x_new = x_min
                 y_new = y_min
                 
                 # Horizontal text:
                 # Max font size based on width (leaving small margin)
                 fs_w = w_new / total_em * 0.95
                 # Max font size based on height (leaving small margin for ascenders/descenders)
                 fs_h = h_new * 0.85
                 fontSize = min(fs_w, fs_h)
            
            fontSize = max(8, fontSize) # Ensure minimum readable size

            # Create text element
            text_elements.append({
                "id": str(uuid.uuid4()),
                "type": "Text",
                "text": text,
                "x": float(x_new), 
                "y": float(y_new),
                "width": float(w_new),
                "height": float(h_new),
                "fontSize": fontSize,
                "fill": "black",
                "rotation": rotation # Add rotation
            })

        if det_results:
            # Prepare detected objects
            for i, object_prediction in enumerate(det_results.object_prediction_list):
                
                category = object_prediction.category.name
                bbox = [object_prediction.bbox.minx, object_prediction.bbox.miny, object_prediction.bbox.maxx, object_prediction.bbox.maxy]
                score = object_prediction.score.value
                
                # Match OCR text to this component
                matched_text = None
                
                # Improved matching: Distance from OCR center to Component Box
                min_score = float('inf')
                best_match = None
                temp_match = None
                # Component bounds
                b_x1, b_y1, b_x2, b_y2 = bbox
                b_cx = (b_x1 + b_x2) / 2
                b_cy = (b_y1 + b_y2) / 2
                
                

                for ocr_box, text, _ in ocr_data:

                    if re.search(r'[\u4e00-\u9fff]', text):  # 包含中文
                        continue

                    # Calculate OCR box center
                    # ocr_box is [[x1,y1], [x2,y1], [x2,y2], [x1,y2]]
                    ox = sum(p[0] for p in ocr_box) / 4
                    oy = sum(p[1] for p in ocr_box) / 4
                    
                    # 1. Distance to Edge (0 if inside)
                    dx = max(b_x1 - ox, 0, ox - b_x2)
                    dy = max(b_y1 - oy, 0, oy - b_y2)
                    dist_edge = math.hypot(dx, dy)

                    # 2. Distance to Center (Tie-breaker for inside, and general proximity)
                    dist_center = math.hypot(b_cx - ox, b_cy - oy)

                    # Combined Score
                    # Heavily penalize being outside, but allow close proximity
                    # If inside, dist_edge is 0, score is just small fraction of center dist
                    # If outside, dist_edge contributes significantly

                    if dist_edge == 0 and not best_match:
                        best_match = text
                        continue
                    elif dist_edge == 0 and best_match:
                        best_match += text
                        continue

                    score_c = dist_edge * 5 + dist_center * 0.1
                    
                    # Threshold
                    if dist_edge < 60: 
                        if score_c < min_score:
                            min_score = score_c
                            temp_match = text

                if not best_match:
                    best_match = temp_match

                if best_match:
                    matched_text = best_match

                anno_list.append({
                    "bbox": bbox,
                    "catgory": category,
                    "category_id": object_prediction.category.id,
                    "score": score
                })
                
                detection_boxes.append({
                    "id": str(uuid.uuid4()),
                    "category": category,
                    "score": float(score),
                    "bbox": [float(x) for x in bbox],
                    "color": CATEGORY_COLORS.get(category, '#808080'),
                    "ocr_text": matched_text  # Add matched OCR text
                })

        # Mask text for line detection (Old comment, logic changed?)
        img_cv = cv2.cvtColor(image_np, cv2.COLOR_RGB2BGR)
        ocr_list = []
        if ocr_results and ocr_results[0]:
            # Support both formats for masking
            res = ocr_results[0]
            polys_to_mask = []
            if isinstance(res, dict) and "rec_polys" in res:
                polys_to_mask = res["rec_polys"]
            elif isinstance(res, list):
                polys_to_mask = [item[0] for item in res if isinstance(item, list) and len(item) >= 1]
                
            for det in polys_to_mask:
                # det is [[x1,y1], [x2,y1], [x2,y2], [x1,y2]]
                # We need bounding rect for simple masking
                xs = [p[0] for p in det]
                ys = [p[1] for p in det]
                x1, y1 = min(xs) + 4, min(ys) + 4
                x2, y2 = max(xs) - 4, max(ys) - 4
                
                # Boundary checks
                x1 = max(0, min(x1, img_cv.shape[1]))
                y1 = max(0, min(y1, img_cv.shape[0]))
                x2 = max(0, min(x2, img_cv.shape[1]))
                y2 = max(0, min(y2, img_cv.shape[0]))
                
                img_cv[int(y1):int(y2), int(x1):int(x2), :] = 255
                ocr_list.append([x1 - 4 , y1 - 4, x2 + 5, y2 + 5])

        cv2.imwrite("aaaa.jpg",img_cv)

        # 4. Line Detection
        final_lines = detect_lines_logic(img_cv, anno_list, ocr_list, det2_boxes)
        white111 = create_white_canvas(img_cv.shape[1],img_cv.shape[0])
        for line in final_lines:
            x1, y1, x2, y2 = map(int, line)
            # 绘制线段，颜色为红色，线宽为2
            cv2.line(white111, (x1, y1), (x2, y2), (0, 0, 255), 2)

        cv2.imwrite("lines.jpg", white111)

        draw_detection_with_lines(img_cv.copy(), det_results, final_lines,"final_lines_with_objects.jpg", ocr_data)
        draw_detection_with_lines(img_cv.copy(), det_results1, final_lines,"final_lines_with_objects1.jpg", ocr_data)


        lines_data = []
        for line in final_lines:
            lines_data.append({
                "id": str(uuid.uuid4()),
                "points": [float(x) for x in line],
                "color": "#FF0000", # Default line color
                "thickness": 2
            })

        # Update global state (Note: For multi-page, this global state might be overwritten by the last page. 
        # The frontend should rely on the returned 'result' dict for per-page data.)
        state.boxes = detection_boxes
        state.lines = lines_data
        state.texts = text_elements
        state.current_image_path = file_path
        
        return {
            "success": True,
            "result": {
                "detection_boxes": detection_boxes,
                "lines": lines_data,
                "texts": text_elements
            }
        }

    except Exception as e:
        traceback.print_exc()
        return {"success": False, "message": str(e)}

from concurrent.futures import ThreadPoolExecutor, as_completed

@app.post("/api/detect_batch")
async def detect_batch(data: Dict[str, Any] = Body(...)):
    try:
        image_ids = data.get("image_ids") or []
        if not image_ids:
            return {"success": False, "message": "No image_ids provided"}
        max_workers = int(data.get("max_workers") or min(4, len(image_ids)))

        tasks = []
        for image_id in image_ids:
            upload_dir = "static/uploads"
            original_filename = f"{image_id}_original.png"
            original_path = os.path.join(upload_dir, original_filename)
            fp = ""
            if os.path.exists(original_path):
                fp = original_path
            else:
                files = [f for f in os.listdir(upload_dir) if f.startswith(image_id) and not f.endswith("_original.png")]
                if files:
                    fp = os.path.join(upload_dir, files[0])
            if fp:
                tasks.append((image_id, fp))

        if not tasks:
            return {"success": False, "message": "No valid images found"}

        results = []
        errors = []

        with ThreadPoolExecutor(max_workers=max_workers) as ex:
            future_to_id = {ex.submit(_process_detection_for_path, fp): img_id for (img_id, fp) in tasks}
            for future in as_completed(future_to_id):
                img_id = future_to_id[future]
                try:
                    res = future.result()
                    results.append({"image_id": img_id, "result": res})
                except Exception as e:
                    errors.append({"image_id": img_id, "error": str(e)})

        return {"success": True, "results": results, "errors": errors}

    except Exception as e:
        traceback.print_exc()
        return {"success": False, "message": str(e)}

@app.post("/api/export_pdf")
async def export_pdf(data: Dict[str, Any] = Body(default=None)):
    try:
        if not state.current_image_path or not os.path.exists(state.current_image_path):
             return {"success": False, "message": "No image loaded or image file missing"}
        
        # Sync state if data provided
        if data:
            boxes = data.get("detection_boxes")
            lines = data.get("lines")
            if boxes is not None:
                state.boxes = boxes
            if lines is not None:
                state.lines = lines
                
        # Load original
        original = Image.open(state.current_image_path).convert("RGB")
        width, height = original.size
        
        # Create white canvas
        canvas = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(canvas)
        
        # Paste boxes
        for box in state.boxes:
            bbox = box.get("bbox")
            if not bbox: continue
            
            x1, y1, x2, y2 = map(int, map(round, bbox))
            # Clamp coordinates
            x1 = max(0, x1)
            y1 = max(0, y1)
            x2 = min(width, x2)
            y2 = min(height, y2)
            
            if x2 > x1 and y2 > y1:
                crop = original.crop((x1, y1, x2, y2))
                canvas.paste(crop, (x1, y1))
                
        # Draw lines
        for line in state.lines:
            points = line.get("points")
            if not points: continue
            
            # Draw as black line
            draw.line(points, fill="black", width=int(line.get("thickness", 2)))
            
        # Save
        filename = f"export_{uuid.uuid4()}.pdf"
        filepath = os.path.join("static/results", filename)
        canvas.save(filepath, "PDF", resolution=100.0)
        
        return {"success": True, "download_url": f"/static/results/{filename}"}
    except Exception as e:
        traceback.print_exc()
        return {"success": False, "message": str(e)}

@app.post("/api/export/dxf")
async def export_dxf(data: Dict[str, Any] = Body(...)):
    try:
        print(data)
        items = data.get("items", [])
        lines = data.get("lines", [])
        target_format = data.get("target_format", "dxf") # Default to dxf if not specified, or match legacy?
        # Legacy behavior was "Try AutoCAD, fallback to DXF".
        # If we want to support explicit DWG request, we should check it.
        
        # If target_format is not explicitly 'dwg' or 'dxf', assume 'dwg' to match previous logic 
        # (which always tried AutoCAD first), OR assume 'dxf' to be safe?
        # Given the endpoint name, let's default to 'dxf' if not provided, 
        # BUT if the user complains "missing DWG", maybe they relied on the implicit behavior.
        # However, since I updated frontend to send 'dwg', I can now be strict.
        if "target_format" not in data:
             # Backward compatibility: Try AutoCAD, but don't fail if it fails.
             target_format = "auto" 

        image_path = state.current_image_path if state.current_image_path else ""
        
        # Ensure directory exists
        os.makedirs("static/results", exist_ok=True)
        
        # Get texts from frontend data or global state
        ocr_texts = data.get("texts")
        if ocr_texts is None:
            ocr_texts = state.texts
            
        dwg_filename = f"pid_export_{uuid.uuid4().hex[:8]}.dwg"
        dwg_output_path = os.path.join("static/results", dwg_filename)
        dwg_output_path = os.path.abspath(dwg_output_path)
        
        # Generate DXF (using ezdxf) - Required for ODA conversion or if DXF requested
        dxf_filename = f"pid_export_{uuid.uuid4().hex[:8]}.dxf"
        dxf_output_path = os.path.join("static/results", dxf_filename)
        
        dxf_success = dwg.export_with_ezdxf(items, lines, ocr_texts, image_path, dxf_output_path)
        
        if not dxf_success:
            return {"success": False, "message": "Failed to generate DXF file"}

        # If DWG requested (or auto)
        if target_format in ["dwg", "auto"]:
            print("Attempting ODA File Converter conversion...")
            oda_success = dwg.export_dwg_via_oda(dxf_output_path, dwg_output_path)
            
            if oda_success:
                 return {"success": True, "download_url": f"/api/download/{dwg_filename}?type=results"}
            
            # If ODA failed:
            if target_format == "dwg":
                # Explicit DWG request failed, fallback to DXF
                return {
                    "success": True, 
                    "download_url": f"/api/download/{dxf_filename}?type=results",
                    "message": "未检测到 ODA File Converter，已自动降级导出为 DXF 格式。"
                }
            
            # If auto, fallback to DXF
            print("ODA conversion failed or tool not found. Returning DXF file (Auto fallback).")
            return {"success": True, "download_url": f"/api/download/{dxf_filename}?type=results"}

        # If DXF requested
        return {"success": True, "download_url": f"/api/download/{dxf_filename}?type=results"}
            
    except Exception as e:
        traceback.print_exc()
        return {"success": False, "message": str(e)}

@app.get("/api/download/{filename}")
async def download_file(filename: str, type: str = "results"):
    if type == "results":
        file_path = os.path.join("static/results", filename)
    else:
        file_path = os.path.join("static/uploads", filename)
        
    if os.path.exists(file_path):
        return FileResponse(file_path, filename=filename)
    return {"success": False, "message": "File not found"}

@app.post("/api/export/vsd_to_xlsx")
def export_vsd_to_xlsx(data: Dict[str, Any] = Body(...)):
    try:
        filename = data.get("filename")
        if not filename:
            return {"success": False, "message": "No filename provided"}
            
        file_path = os.path.join("static/uploads", filename)
        if not os.path.exists(file_path):
            return {"success": False, "message": "VSD file not found"}
            
        import jpype
       
        jpype.startJVM()
            
        from asposediagram.api import Diagram, SaveFileFormat, License
        
        lic = License()
        lic.setLicense("./license/Aspose.DiagramforPythonviaJava.lic")
        with open('./license/Aspose.DiagramforPythonviaJava.lic', 'rb') as f:
            lic.setLicense(f.read())
            
        vsdx_path = file_path
        if file_path.lower().endswith(".vsd"):
            vsdx_path = file_path + "x"
            diagram = Diagram(file_path)
            diagram.save(vsdx_path, SaveFileFormat.VSDX)
            
        out_filename = f"vsd_export_{uuid.uuid4().hex[:8]}.xlsx"
        out_path = os.path.join("static/results", out_filename)
        
        from visio import VsdxToExcel
        converter = VsdxToExcel(vsdx_path, out_path)
        converter.run()
        
        return {"success": True, "download_url": f"/api/download/{out_filename}?type=results"}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"success": False, "message": str(e)}

@app.post("/api/bom")
async def generate_bom(data: Dict[str, Any] = Body(...)):
    try:
        items = data.get("items", []) or []
        lines = data.get("lines", []) or []
        if not items and not lines:
            return {"success": False, "message": "No items to generate BOM"}

        category_cn_map = CATEGORY_CN_MAP

        bom_counts: Dict[str, int] = {}
        for item in items:
            category = item.get("category", "Unknown")
            category_cn = category_cn_map.get(category, category)
            bom_counts[category_cn] = bom_counts.get(category_cn, 0) + 1

        filename = f"bom_{uuid.uuid4()}.xlsx"
        filepath = os.path.join("static/results", filename)
        
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "BOM List"

        ws.append(["元器件总数", "线段总数"])
        ws.append([len(items), len(lines)])
        ws.append([])

        ws.append(["类别(中文)", "数量"])
        for cat_cn, count in sorted(bom_counts.items(), key=lambda x: (-x[1], x[0])):
            ws.append([cat_cn, count])
        ws.append([])

        ws.append(["类型", "类别(中文)", "类别(英文)", "id", "x1", "y1", "x2", "y2", "长度", "粗细"])

        for item in items:
            category = item.get("category", "Unknown")
            category_cn = category_cn_map.get(category, category)
            bbox = item.get("bbox") or [None, None, None, None]
            x1, y1, x2, y2 = bbox[:4]
            ws.append([
                "元器件",
                category_cn,
                category,
                item.get("id", ""),
                int(round(x1)) if isinstance(x1, (int, float)) else x1,
                int(round(y1)) if isinstance(y1, (int, float)) else y1,
                int(round(x2)) if isinstance(x2, (int, float)) else x2,
                int(round(y2)) if isinstance(y2, (int, float)) else y2,
                "",
                ""
            ])

        for line in lines:
            points = line.get("points") or [None, None, None, None]
            x1, y1, x2, y2 = points[:4]
            length = ""
            if isinstance(x1, (int, float)) and isinstance(y1, (int, float)) and isinstance(x2, (int, float)) and isinstance(y2, (int, float)):
                length = int(round(math.hypot(x2 - x1, y2 - y1)))
            thickness = line.get("thickness", "")
            ws.append([
                "线段",
                "",
                "",
                line.get("id", ""),
                int(round(x1)) if isinstance(x1, (int, float)) else x1,
                int(round(y1)) if isinstance(y1, (int, float)) else y1,
                int(round(x2)) if isinstance(x2, (int, float)) else x2,
                int(round(y2)) if isinstance(y2, (int, float)) else y2,
                length,
                thickness
            ])
            
        wb.save(filepath)
            
        return {
            "success": True,
            "download_url": f"/api/download/{filename}?type=results"
        }
    except Exception as e:
        return {"success": False, "message": str(e)}

import mcp_server
from langchain_mcp_adapters.tools import load_mcp_tools
from langchain_classic.agents import AgentExecutor, create_openai_tools_agent
from langchain.chat_models import init_chat_model
from langchain_classic import hub
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver

import json

# --- Agent Logic ---

memory = InMemorySaver()

async def process_command_with_agent(command: str , memory_id: str) -> str:
    """
    Process command using a simulated Agent or LLM Agent if available.
    """
    
    # 1. Try LLM Agent (OpenAI/DeepSeek)
    
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    base_url = "https://api.deepseek.com" if os.environ.get("DEEPSEEK_API_KEY") and not os.environ.get("OPENAI_API_KEY") else None
    model = "deepseek-chat" if os.environ.get("DEEPSEEK_API_KEY") and not os.environ.get("OPENAI_API_KEY") else "gpt-4o"

    if api_key:
        try:
            #servers_cfg = load_servers("D:\PID_project1\pid_det_1\servers_config.json")
            #tools = load_mcp_tools(servers_cfg)

            #tools = await mcp_client.get_tools()
            #print("\n已连接到服务器，支持以下工具:", [tool.name for tool in tools]) 

            tools = [mcp_server.delete_component, mcp_server.modify_component, mcp_server.move_component,  mcp_server.query_components, mcp_server.set_component_coords, mcp_server.add_component]
            comp_counts = {}
            for box in state.boxes:
                cat = box.get("category", "Unknown")
                comp_counts[cat] = comp_counts.get(cat, 0) + 1
            
            stats_list = [f"{k}: {v}" for k, v in comp_counts.items()]
            stats_str = ", ".join(stats_list) if stats_list else "当前无组件"

            system_prompt = (
                        f'''你是一名图纸检测智能助手，当前系统实时状态为： [{stats_str}].
                        你有几个工具可以调用：
                        1. 若用户要求删除、修改、移动组件坐标或添加组件，调用对应的mcp工具接口。
                        2. 用户指令中“修改A为B”或“change A to B”表示将组件A修改为类别/名称B，调用mcp工具。
                        3. 移动组件时，方向需按以下规则转换：“左”对应负dx值，“右”对应正dx值，“上”对应负dy值，“下”对应正dy值，根据用户指令调用mcp工具）。
                        4. 若用户要求在特定位置添加组件，调用add_component工具。
                        5. 对于计数类问题，直接基于{stats_str}中的实时状态数据回答。
                        ''')

            agent = create_agent(model, tools=tools, system_prompt=system_prompt,checkpointer=memory)
            config = {"configurable": {"thread_id": "1"}}
            response = await agent.ainvoke({"messages": [{"role": "user", "content": command}]},config)
            print(f"\nAI: {response['messages'][-1].content}")
            print(response)
            
            return response['messages'][-1].content or "Agent returned empty response."

        except Exception as e:
            print(f"Agent Error: {e}")
            # Fall through to rule-based
   
    return f"Agent 加载失败"

# --- End Agent Logic ---

@app.post("/api/command")
async def process_command(data: Dict[str, Any] = Body(...)):
    """
    Simple command processor for conversational editing.
    Expected data: { "command": "...", "detection_boxes": [...], "lines": [...] }
    """
    try:
        command = data.get("command", "").lower()
        
        # 1. Sync State with Request (in case frontend has unsaved edits)
        # Note: If we rely fully on backend state, we might skip this.
        # But to be safe, let's update state if provided, or use state if request is empty.
        req_boxes = data.get("detection_boxes", [])
        req_lines = data.get("lines", [])
        
        if req_boxes:
            state.boxes = req_boxes
        if req_lines:
            state.lines = req_lines

        memory_id = "1"
        # 2. Use Agent Approach
        response_msg = await process_command_with_agent(command,memory_id)
        
        # 3. Determine action based on state changes or response content
        # Ideally, the agent would return structured actions, but for now we infer
        action = "none"
        if "delete" in command or "删除" in command or "modify" in command or "修改" in command or "add" in command or "添加" in command:
             # Just conservative update
             action = "update_all"

        return {
            "success": True,
            "message": response_msg,
            "action": action,
            "result": {
                "detection_boxes": state.boxes, # Return UPDATED state
                "lines": state.lines
            }
        }
    except Exception as e:
        return {"success": False, "message": str(e)}

@app.post("/api/export/kg")
async def export_kg(data: Dict[str, Any] = Body(...)):
    try:
        nodes_data = data.get("nodes", [])
        edges_data = data.get("edges", [])
        
        # 1. Map UUIDs to Integer IDs
        uuid_to_int = {}
        next_id = 1
        
        # Create CSV buffers
        nodes_buffer = io.StringIO()
        edges_buffer = io.StringIO()
        
        nodes_writer = csv.writer(nodes_buffer)
        edges_writer = csv.writer(edges_buffer)
        
        # Write Headers
        nodes_writer.writerow(["id", "name", "type"])
        edges_writer.writerow(["start_id", "end_id", "relation_type", "distance"])
        
        # Process Nodes
        for node in nodes_data:
            uuid_id = node.get("id")
            if not uuid_id: continue
            
            if uuid_id not in uuid_to_int:
                uuid_to_int[uuid_id] = next_id
                next_id += 1
            
            int_id = uuid_to_int[uuid_id]
            # Use 'category' for type, 'text' for name (default to category if empty)
            label = node.get("category", "Unknown")
            all_type = "元器件"
            
            nodes_writer.writerow([int_id, label, all_type])
            
        # Process Edges
        seen_edges = set()
        for edge in edges_data:
            start_uuid = edge.get("start")
            end_uuid = edge.get("end")
            
            # Skip if endpoints are missing or not in our node list
            if start_uuid not in uuid_to_int or end_uuid not in uuid_to_int:
                continue
                
            start_id = uuid_to_int[start_uuid]
            end_id = uuid_to_int[end_uuid]
            
            # Filter out self-loops (start and end are the same)
            if start_id == end_id:
                continue
                
            # Deduplicate identical edges between the same two nodes
            # Treat (A, B) and (B, A) as the same connection to avoid redundant bidirectional lines
            edge_tuple = tuple(sorted([start_id, end_id]))
            if edge_tuple in seen_edges:
                continue
            seen_edges.add(edge_tuple)
            
            # Calculate distance
            points = edge.get("points", [0, 0, 0, 0])
            if points and len(points) >= 4:
                x1, y1, x2, y2 = points[:4]
                distance = math.hypot(x2 - x1, y2 - y1)
                distance = round(distance, 2)
            else:
                distance = 0
                
            edges_writer.writerow([start_id, end_id, "LINK", distance])
            
        # Create ZIP
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
            # utf-8-sig for Excel compatibility
            zip_file.writestr("nodes.csv", nodes_buffer.getvalue().encode('utf-8-sig')) 
            zip_file.writestr("relationships.csv", edges_buffer.getvalue().encode('utf-8-sig'))
            
        zip_buffer.seek(0)
        
        filename = f"kg_export_{uuid.uuid4().hex[:8]}.zip"
        
        return StreamingResponse(
            zip_buffer, 
            media_type="application/zip", 
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
        
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"success": False, "message": str(e)})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
