import os
import math
import time
import sys
import cv2
import numpy as np
import ezdxf
from ezdxf import units
from ezdxf import path as ezdxf_path
import xml.etree.ElementTree as ET
from PIL import Image
import uuid
import re
import shutil
import subprocess
import platform
import tempfile

from utils.utilss import *
# Import main to access models and utils
# Ensure sys.path includes current directory
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

import main
try:
    import pid_symbols
except ImportError:
    from backend import pid_symbols

PID_SYMBOLS = pid_symbols.PID_SYMBOLS

def arc_to_points(start, rx, ry, rot, large_arc, sweep, end, segments=20):
    """
    Helper to convert SVG Arc (A) to list of points
    """
    x1, y1 = start
    x2, y2 = end
    
    if rx == 0 or ry == 0:
        return [(x2, y2)]
    if x1 == x2 and y1 == y2:
        return []
        
    rx = abs(rx)
    ry = abs(ry)
    
    phi = math.radians(rot)
    
    dx = (x1 - x2) / 2.0
    dy = (y1 - y2) / 2.0
    x1p = math.cos(phi) * dx + math.sin(phi) * dy
    y1p = -math.sin(phi) * dx + math.cos(phi) * dy
    
    lambda_val = (x1p**2) / (rx**2) + (y1p**2) / (ry**2)
    if lambda_val > 1:
        scale = math.sqrt(lambda_val)
        rx *= scale
        ry *= scale
        
    sign = -1 if (large_arc == sweep) else 1
    numerator = (rx**2)*(ry**2) - (rx**2)*(y1p**2) - (ry**2)*(x1p**2)
    denominator = (rx**2)*(y1p**2) + (ry**2)*(x1p**2)
    sq = max(0, numerator / denominator) if denominator != 0 else 0
    coef = sign * math.sqrt(sq)
    cxp = coef * ((rx * y1p) / ry)
    cyp = coef * (-(ry * x1p) / rx)
    
    cx = math.cos(phi) * cxp - math.sin(phi) * cyp + (x1 + x2) / 2.0
    cy = math.sin(phi) * cxp + math.cos(phi) * cyp + (y1 + y2) / 2.0
    
    def angle(ux, uy, vx, vy):
        sign = 1 if (ux*vy - uy*vx) >= 0 else -1
        dot = ux*vx + uy*vy
        l_u = math.sqrt(ux**2 + uy**2)
        l_v = math.sqrt(vx**2 + vy**2)
        if l_u == 0 or l_v == 0: return 0
        val = dot / (l_u * l_v)
        val = max(-1, min(1, val))
        return sign * math.acos(val)
        
    theta1 = angle(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    d_theta = angle((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    
    if not sweep and d_theta > 0:
        d_theta -= 2 * math.pi
    elif sweep and d_theta < 0:
        d_theta += 2 * math.pi
        
    points = []
    for i in range(1, segments + 1):
        rate = i / segments
        theta = theta1 + rate * d_theta
        x = cx + rx * math.cos(theta) * math.cos(phi) - ry * math.sin(theta) * math.sin(phi)
        y = cy + rx * math.cos(theta) * math.sin(phi) + ry * math.sin(theta) * math.cos(phi)
        points.append((x, y))
        
    return points

def cubic_bezier_to_points(p0, p1, p2, p3, segments=10):
    """Calculate points for a cubic bezier curve"""
    points = []
    for i in range(1, segments + 1):
        t = i / segments
        t2 = t * t
        t3 = t2 * t
        mt = 1 - t
        mt2 = mt * mt
        mt3 = mt2 * mt
        
        x = mt3 * p0[0] + 3 * mt2 * t * p1[0] + 3 * mt * t2 * p2[0] + t3 * p3[0]
        y = mt3 * p0[1] + 3 * mt2 * t * p1[1] + 3 * mt * t2 * p2[1] + t3 * p3[1]
        points.append((x, y))
    return points

def parse_svg_path_to_polylines(d):
    """
    Simple SVG path parser for M, L, Z, A, C, H, V commands.
    Returns list of polylines (list of (x, y)).
    """
    tokens = re.findall(r'[a-zA-Z]|[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?', d)
    
    polylines = []
    current_poly = []
    current_pos = (0, 0)
    start_pos = (0, 0)
    
    i = 0
    last_cmd = None
    while i < len(tokens):
        cmd = tokens[i]
        # Check if cmd is a number (implicit command repetition)
        if not cmd[0].isalpha():
            # Implicit command handling
            if last_cmd:
                if last_cmd == 'M':
                    cmd = 'L'
                else:
                    cmd = last_cmd
            else:
                i += 1
                continue
        else:
            last_cmd = cmd
            i += 1

        if cmd == 'M':
            if current_poly:
                polylines.append(current_poly)
            x = float(tokens[i]); i += 1
            y = float(tokens[i]); i += 1
            current_pos = (x, y)
            start_pos = (x, y)
            current_poly = [current_pos]
            
        elif cmd == 'L':
            x = float(tokens[i]); i += 1
            y = float(tokens[i]); i += 1
            current_pos = (x, y)
            current_poly.append(current_pos)
            
        elif cmd == 'H':
            x = float(tokens[i]); i += 1
            current_pos = (x, current_pos[1])
            current_poly.append(current_pos)
            
        elif cmd == 'V':
            y = float(tokens[i]); i += 1
            current_pos = (current_pos[0], y)
            current_poly.append(current_pos)
            
        elif cmd == 'C':
            x1 = float(tokens[i]); i += 1
            y1 = float(tokens[i]); i += 1
            x2 = float(tokens[i]); i += 1
            y2 = float(tokens[i]); i += 1
            x = float(tokens[i]); i += 1
            y = float(tokens[i]); i += 1
            
            pts = cubic_bezier_to_points(current_pos, (x1, y1), (x2, y2), (x, y))
            current_poly.extend(pts)
            current_pos = (x, y)
            
        elif cmd == 'Z' or cmd == 'z':
            if current_poly and start_pos != current_pos:
                current_poly.append(start_pos)
            current_pos = start_pos
            polylines.append(current_poly)
            current_poly = []
            
        elif cmd == 'A':
            rx = float(tokens[i]); i += 1
            ry = float(tokens[i]); i += 1
            rot = float(tokens[i]); i += 1
            large_arc = int(tokens[i]); i += 1
            sweep = int(tokens[i]); i += 1
            ex = float(tokens[i]); i += 1
            ey = float(tokens[i]); i += 1
            
            pts = arc_to_points(current_pos, rx, ry, rot, large_arc, sweep, (ex, ey))
            current_poly.extend(pts)
            current_pos = (ex, ey)
            
    if current_poly:
        polylines.append(current_poly)
        
    return polylines

def run_detection(file_path):
    """
    Run detection logic extracted from main.py
    """
    print(f"Processing image: {file_path}")
    
    # Load models if not loaded
    main.load_models()
    
    # Check if image exists
    if not os.path.exists(file_path):
        print(f"Error: File not found {file_path}")
        return None, None

    # Load image
    image = Image.open(file_path).convert("RGB")
    image_np = np.array(image)
    
    # 1. Object Detection
    print("Running object detection...")
    det_results = None
    if main.detection_model:
        from sahi.predict import get_sliced_prediction
        det_results = get_sliced_prediction(
            image_np,
            main.detection_model,
            slice_height=960,
            slice_width=960,
            overlap_height_ratio=0.4,
            overlap_width_ratio=0.4
        )
        
        # NMS
        det_results = main.advanced_nms(
            det_results,
            iou_threshold=0.15,
            score_threshold=0.5,
            per_class_nms=False
        )
    else:
        print("Warning: Detection model not loaded.")

    # 2. OCR
    print("Running OCR...")
    ocr_results = []
    if main.ocr_model:
        ocr_results = main.ocr_model.ocr(file_path)

    # 3. Post Process
    anno_list = []
    detection_boxes = []
    
    # OCR Data
    ocr_data = [] 
    if ocr_results and ocr_results[0]:
        res = ocr_results[0]
        if isinstance(res, dict) and "rec_polys" in res:
            polys = res.get("rec_polys", [])
            texts = res.get("rec_texts", [])
            if len(polys) == len(texts):
                for p, t in zip(polys, texts):
                    ocr_data.append((p, t))
        elif isinstance(res, list):
            for item in res:
                if isinstance(item, list) and len(item) >= 2:
                    box = item[0]
                    text_obj = item[1]
                    if isinstance(text_obj, (list, tuple)) and len(text_obj) > 0:
                        ocr_data.append((box, text_obj[0]))

    if det_results:
        for object_prediction in det_results.object_prediction_list:
            bbox = [object_prediction.bbox.minx, object_prediction.bbox.miny, object_prediction.bbox.maxx, object_prediction.bbox.maxy]
            category = object_prediction.category.name
            score = object_prediction.score.value
            
            # Match OCR
            matched_text = None
            min_score = float('inf')
            best_match = None
            temp_match = None
            b_x1, b_y1, b_x2, b_y2 = bbox
            b_cx = (b_x1 + b_x2) / 2
            b_cy = (b_y1 + b_y2) / 2

            for ocr_box, text in ocr_data:
                if re.search(r'[\u4e00-\u9fff]', text): continue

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

                s = dist_edge * 5 + dist_center * 0.1
                
                if dist_edge < 60: 
                    if s < min_score:
                        min_score = s
                        temp_match = text

            if not best_match: best_match = temp_match
            if best_match: matched_text = best_match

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
                "color": main.CATEGORY_COLORS.get(category, '#808080'),
                "ocr_text": matched_text
            })

    # Mask text for line detection
    img_cv = cv2.cvtColor(image_np, cv2.COLOR_RGB2BGR)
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
            x1, y1 = min(xs), min(ys)
            x2, y2 = max(xs), max(ys)
            x1 = max(0, min(x1, img_cv.shape[1]))
            y1 = max(0, min(y1, img_cv.shape[0]))
            x2 = max(0, min(x2, img_cv.shape[1]))
            y2 = max(0, min(y2, img_cv.shape[0]))
            img_cv[int(y1):int(y2), int(x1):int(x2), :] = 255

    # 4. Line Detection
    print("Running line detection...")
    final_lines = detect_lines_logic(img_cv, anno_list)
    
    lines_data = []
    for line in final_lines:
        lines_data.append({
            "id": str(uuid.uuid4()),
            "points": [float(x) for x in line],
            "color": "#FF0000",
            "thickness": 2
        })
    
    return detection_boxes, lines_data

def draw_svg_to_dxf(msp, svg_str, x1, y_top, x2, y_bottom, sym_w, sym_h, layer='Components'):
    """Helper to draw SVG content to DXF ModelSpace"""
    try:
        root = ET.fromstring(f"<svg>{svg_str}</svg>")
        
        width = x2 - x1
        height = y_top - y_bottom
        
        sx = width / sym_w if sym_w > 0 else 1
        sy = height / sym_h if sym_h > 0 else 1
        
        def trans(x, y):
            return (x1 + float(x) * sx, y_top - float(y) * sy)

        for elem in root.iter():
            tag = elem.tag.replace('{http://www.w3.org/2000/svg}', '')
            attr = elem.attrib
            
            # Skip definition tags and their children ideally, but for simplicity we just ignore the tags themselves
            if tag in ['svg', 'g', 'defs', 'mask', 'clipPath']:
                continue
            
            # Check for invisible bounding boxes or spacer elements
            # If an element explicitly has fill="none" and has no stroke (or stroke="none"), it is invisible.
            if attr.get('fill', '').lower() == 'none' and attr.get('stroke', 'none').lower() == 'none':
                continue
            
            dxf_attribs = {'layer': layer}
            
            if tag == 'line':
                p1 = trans(attr.get('x1', 0), attr.get('y1', 0))
                p2 = trans(attr.get('x2', 0), attr.get('y2', 0))
                msp.add_line(p1, p2, dxfattribs=dxf_attribs)
                
            elif tag == 'rect':
                x = float(attr.get('x', 0))
                y = float(attr.get('y', 0))
                w = float(attr.get('width', 0))
                h = float(attr.get('height', 0))
                pts = [
                    trans(x, y),
                    trans(x+w, y),
                    trans(x+w, y+h),
                    trans(x, y+h)
                ]
                msp.add_lwpolyline(pts, dxfattribs={**dxf_attribs, 'closed': True})
                
            elif tag == 'circle':
                cx = float(attr.get('cx', 0))
                cy = float(attr.get('cy', 0))
                r = float(attr.get('r', 0))
                if r == 0: continue
                center = trans(cx, cy)
                
                rx = r * sx
                ry = r * sy
                
                if abs(rx - ry) < 1e-4:
                    msp.add_circle(center, rx, dxfattribs=dxf_attribs)
                else:
                    if rx >= ry:
                        major = (rx, 0, 0)
                        ratio = ry / rx
                    else:
                        major = (0, -ry, 0)
                        ratio = rx / ry
                    msp.add_ellipse(center, major_axis=major, ratio=ratio, dxfattribs=dxf_attribs)

            elif tag == 'ellipse':
                cx = float(attr.get('cx', 0))
                cy = float(attr.get('cy', 0))
                rx_raw = float(attr.get('rx', 0))
                ry_raw = float(attr.get('ry', 0))
                if rx_raw == 0 or ry_raw == 0: continue
                
                center = trans(cx, cy)
                rx = rx_raw * sx
                ry = ry_raw * sy
                
                if rx >= ry:
                    major = (rx, 0, 0)
                    ratio = ry / rx
                else:
                    major = (0, -ry, 0)
                    ratio = rx / ry
                msp.add_ellipse(center, major_axis=major, ratio=ratio, dxfattribs=dxf_attribs)

            elif tag == 'polygon':
                points_str = attr.get('points', '')
                if not points_str: continue
                coords = [float(v) for v in re.split(r'[ ,]+', points_str.strip()) if v]
                pts = []
                for i in range(0, len(coords), 2):
                    if i+1 < len(coords):
                        pts.append(trans(coords[i], coords[i+1]))
                msp.add_lwpolyline(pts, dxfattribs={**dxf_attribs, 'closed': True})
            
            elif tag == 'path':
                d = attr.get('d', '')
                if not d: continue
                paths = parse_svg_path_to_polylines(d)
                for pts in paths:
                    if not pts: continue
                    
                    pts_transformed = []
                    for px, py in pts:
                        pts_transformed.append(trans(px, py))
                    
                    # Check closed
                    closed = False
                    if len(pts) > 2:
                        dx = pts[0][0] - pts[-1][0]
                        dy = pts[0][1] - pts[-1][1]
                        if dx*dx + dy*dy < 1e-6:
                            closed = True
                            
                    msp.add_lwpolyline(pts_transformed, dxfattribs={**dxf_attribs, 'closed': closed})
            
            elif tag == 'text':
                x = float(attr.get('x', 0))
                y = float(attr.get('y', 0))
                text = elem.text
                if text:
                    pos = trans(x, y)
                    fs = float(attr.get('font-size', 12))
                    h_text = fs * min(sx, sy)
                    
                    # Handle alignment
                    align = 1 # Top-Left (default for MText)
                    if attr.get('text-anchor') == 'middle':
                        align = 2 # Top-Center (or Middle-Center, depending on SVG y anchor. SVG usually anchors at baseline)
                        # SVG text anchor middle is horizontally middle. 
                        # We use 8 (Bottom-Center) to simulate baseline center, or 5 (Middle-Center)
                        align = 8
                    
                    msp.add_mtext(text, dxfattribs={
                        **dxf_attribs,
                        'char_height': h_text,
                        'insert': pos,
                        'attachment_point': align
                    })
                    
    except Exception as e:
        print(f"Error drawing DXF SVG: {e}")

def export_with_ezdxf(boxes, lines, texts, image_path, output_path):
    """Use ezdxf to create a DXF file"""
    try:
        doc = ezdxf.new('R2010')
        doc.units = units.MM
        msp = doc.modelspace()
        
        # Setup Text Style for Chinese
        if 'SimSun' not in doc.styles:
            doc.styles.new('SimSun', dxfattribs={'font': 'simsun.ttc'})
        
        doc.layers.new(name='Components', dxfattribs={'color': 1})
        doc.layers.new(name='Lines', dxfattribs={'color': 7})
        doc.layers.new(name='Texts', dxfattribs={'color': 7})
        
        image_height = 0
        if os.path.exists(image_path):
             with Image.open(image_path) as img:
                 image_height = img.height
        
        def transform_y(y):
            if image_height > 0:
                return image_height - y
            return -y 
            
        def draw_dxf_symbol(msp, category, x1, y1, x2, y2):
            # Transform coords
            ty1 = transform_y(y1) # Top (Higher Y)
            ty2 = transform_y(y2) # Bottom (Lower Y)
            
            # Find symbol
            symbol_def = None
            cat_lower = category.lower()
            
            if category in PID_SYMBOLS:
                symbol_def = PID_SYMBOLS[category]
            else:
                for k, v in PID_SYMBOLS.items():
                    if k.lower() == cat_lower:
                        symbol_def = v
                        break
                if not symbol_def:
                    for k, v in PID_SYMBOLS.items():
                        if cat_lower in k.lower() or k.lower() in cat_lower:
                            symbol_def = v
                            break
            
            if symbol_def and 'svg' in symbol_def:
                # 绘制SVG内容填充bbox (还原为画布/bbox尺寸)
                draw_svg_to_dxf(msp, symbol_def['svg'], x1, ty1, x2, ty2, symbol_def['width'], symbol_def['height'])
                return

            # 如果没有找到匹配的SVG符号定义，生成降级几何图形或提示
            width = x2 - x1
            height = ty1 - ty2
            cx = x1 + width / 2
            cy = ty2 + height / 2
            
            try:
                # 默认降级绘制：绘制一个带叉的矩形表示缺失符号
                msp.add_lwpolyline([(x1, ty2), (x2, ty2), (x2, ty1), (x1, ty1)], dxfattribs={'layer': 'Components', 'closed': True})
                msp.add_line((x1, ty2), (x2, ty1), dxfattribs={'layer': 'Components'})
                msp.add_line((x1, ty1), (x2, ty2), dxfattribs={'layer': 'Components'})
                
                # 添加文字标签，说明这是什么组件
                msp.add_mtext(category, dxfattribs={
                    'layer': 'Components',
                    'char_height': min(abs(width), abs(height)) * 0.2,
                    'insert': (cx, cy),
                    'attachment_point': 5
                })
            except Exception as e:
                print(f"Error drawing DXF symbol fallback: {e}")
                pass

        for box in boxes:
            bbox = box.get("bbox")
            if not bbox: continue
            x1, y1, x2, y2 = bbox
            
            cat = box.get("category", "")
            draw_dxf_symbol(msp, cat, x1, y1, x2, y2)
            
            # Removed component label to prioritize original OCR text position
            # ocr = box.get("ocr_text", "")
            # label = f"{cat} {ocr}".strip()
            # if label:
            #     msp.add_text(label, dxfattribs={
            #         'layer': 'Components',
            #         'height': 12
            #     }).set_placement((x1, transform_y(y1) + 2))

        for line in lines:
            pts = line.get("points")
            if not pts: continue
            x1, y1, x2, y2 = pts
            msp.add_line(
                (x1, transform_y(y1)),
                (x2, transform_y(y2)),
                dxfattribs={'layer': 'Lines'}
            )
            
        # Draw independent OCR texts
        for text in texts:
            content = text.get("text", "")
            if not content: continue
            
            x = text.get("x", 0)
            y = text.get("y", 0)
            w = text.get("width", 0)
            h = text.get("height", 12)
            rotation_deg = text.get("rotation", 0)
            
            # Calculate center
            cx = x + w / 2
            cy = y + h / 2
            
            # For vertically rotated text (e.g. around 90 or 270 degrees), 
            # the width/height semantics might be swapped in the frontend bounding box.
            # We use the smaller dimension as the baseline for font size to prevent it from becoming too large.
            effective_height = min(w, h) if abs(rotation_deg) % 180 in [90, 270] else h
            
            # Ensure reasonable font size
            font_size = max(float(effective_height) * 0.6, 4)
            
            msp.add_mtext(content, dxfattribs={
                'layer': 'Texts',
                'char_height': font_size,
                'style': 'SimSun',
                'insert': (cx, transform_y(cy)),
                'attachment_point': 5, # ezdxf.enums.MTextEntityAlignment.MIDDLE_CENTER
                'rotation': -rotation_deg # ezdxf uses degrees counter-clockwise
            })

        doc.saveas(output_path)
        print(f"DXF saved to {output_path}")
        return True
    except Exception as e:
        print(f"Error saving DXF: {e}")
        return False

def export_dwg_via_oda(dxf_path, output_dwg_path):
    """
    Convert DXF to DWG using ODA File Converter (CLI tool).
    Supports both Windows and Linux.
    """
    # 1. Determine ODA File Converter executable path
    oda_exe = None
    system = platform.system()
    
    if system == "Windows":
        # Check standard installation paths
        possible_paths = [
            r"C:\Program Files\ODA\ODAFileConverter 27.1.0\ODAFileConverter.exe",
            r"C:\Program Files\ODA\ODAFileConverter\ODAFileConverter.exe"
        ]
        # Also check PATH
        if shutil.which("ODAFileConverter.exe"):
            oda_exe = "ODAFileConverter.exe"
        else:
            for p in possible_paths:
                if os.path.exists(p):
                    oda_exe = p
                    break
    elif system == "Linux":
        # On Linux, it's usually in /usr/bin/ODAFileConverter or similar
        if shutil.which("ODAFileConverter"):
            oda_exe = "ODAFileConverter"
        elif os.path.exists("/usr/bin/ODAFileConverter"):
             oda_exe = "/usr/bin/ODAFileConverter"

    if not oda_exe:
        print(f"ODA File Converter not found (OS: {system}). Cannot convert DXF to DWG.")
        return False

    print(f"Using ODA File Converter: {oda_exe}")

    # 2. Setup temporary directories for conversion
    # ODA File Converter works on directories, so we isolate the file.
    try:
        with tempfile.TemporaryDirectory() as temp_in_dir, tempfile.TemporaryDirectory() as temp_out_dir:
            # Copy source DXF to input directory
            temp_dxf_name = os.path.basename(dxf_path)
            temp_dxf_path = os.path.join(temp_in_dir, temp_dxf_name)
            shutil.copy2(dxf_path, temp_dxf_path)
            
            # 3. Run conversion command
            # Usage: ODAFileConverter "Input Folder" "Output Folder" "Output Version" "Output Type" "Recurse" "Audit"
            cmd = [oda_exe, temp_in_dir, temp_out_dir, "ACAD2018", "DWG", "0", "0"]
            
            print(f"Running ODA conversion: {' '.join(cmd)}")
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            
            if result.returncode != 0:
                print(f"ODA File Converter failed with code {result.returncode}")
                print(f"Stdout: {result.stdout}")
                print(f"Stderr: {result.stderr}")
                return False
                
            # 4. Check for output file
            # The output filename will have .dwg extension
            expected_dwg_name = os.path.splitext(temp_dxf_name)[0] + ".dwg"
            temp_dwg_path = os.path.join(temp_out_dir, expected_dwg_name)
            
            if os.path.exists(temp_dwg_path):
                # Copy result to final destination
                shutil.copy2(temp_dwg_path, output_dwg_path)
                print(f"Successfully converted to DWG: {output_dwg_path}")
                return True
            else:
                print(f"Expected output file not found: {temp_dwg_path}")
                # List directory contents for debugging
                print(f"Output dir contents: {os.listdir(temp_out_dir)}")
                return False
                
    except Exception as e:
        print(f"Exception during ODA conversion: {e}")
        return False

def main_process():
    # Input/Output paths
    input_path = r"D:\PID_project1\pid_det_3\input\beijing.png"
    
    # Ensure input exists
    if not os.path.exists(input_path):
        print(f"Input file not found: {input_path}")
        # Try to find it relative to current dir
        input_path = os.path.join(current_dir, "input", "beijing.png")
        if not os.path.exists(input_path):
             print(f"Still not found: {input_path}")
             return

    # Run detection
    print("Starting detection process...")
    boxes, lines = run_detection(input_path)
    
    if boxes is None:
        print("Detection failed.")
        return

    print(f"Detected {len(boxes)} components and {len(lines)} lines.")

    # 1. Export using ezdxf (Robust way)
    dxf_output = os.path.join(current_dir, "beijing_export.dxf")
    export_with_ezdxf(boxes, lines, [], input_path, dxf_output)
    
    # 2. Try to use AutoCAD via COM if available (Optional, for .dwg requirement)
    dwg_output = os.path.join(current_dir, "beijing_export.dwg")
    
    try:
        gen = AutoCADGenerator()
        if gen.connect():
            print("AutoCAD available, generating DWG...")
            if gen.create_document():
                gen.add_layer('Components', 1)
                gen.add_layer('Lines', 7)
                
                # We need image height for Y-transform
                image_height = 0
                with Image.open(input_path) as img:
                    image_height = img.height
                
                def transform_y(y):
                    return image_height - y

                for box in boxes:
                    bbox = box.get("bbox")
                    if not bbox: continue
                    x1, y1, x2, y2 = bbox
                    
                    # 转换坐标到 AutoCAD (Y轴向上)
                    # image: y1(top) < y2(bottom)
                    # autocad: ty1(top) > ty2(bottom)
                    ty1 = transform_y(y1)
                    ty2 = transform_y(y2)
                    
                    # 确保传入 draw_symbol 的是 (x1, y_top, x2, y_bottom)
                    # 在 AutoCAD 中，ty1 是上方(较大的Y)，ty2 是下方(较小的Y)
                    
                    category = box.get("category", "")
                    
                    # 绘制符号模型
                    gen.draw_symbol(category, x1, ty1, x2, ty2, layer='Components')
                    
                    # ocr = box.get("ocr_text", "")
                    # label = f"{category} {ocr}".strip()
                    # if label:
                    #     # 文字放在符号上方
                    #     gen.add_text(label, [x1, ty1 + 2, 0], 12, layer='Components')

                for line in lines:
                    pts = line.get("points")
                    if not pts: continue
                    x1, y1, x2, y2 = pts
                    gen.add_line([x1, transform_y(y1), 0], [x2, transform_y(y2), 0], layer='Lines')

                gen.zoom_all()
                gen.save(dwg_output)
                print(f"DWG saved to {dwg_output}")
        else:
            print("AutoCAD not found or COM error. Skipping DWG generation via AutoCAD.")
            print(f"Please use the generated DXF file: {dxf_output}")
    except Exception as e:
        print(f"AutoCAD automation failed: {e}")
        print(f"Please use the generated DXF file: {dxf_output}")

if __name__ == "__main__":
    main_process()
