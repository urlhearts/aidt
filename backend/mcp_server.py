import math
import re
import uuid
from typing import List, Dict, Any, Optional
from mcp.server.fastmcp import FastMCP
import state
from state import CATEGORY_KEYWORDS, CATEGORY_COLORS, CATEGORY_CN_MAP

# Initialize MCP Server
mcp = FastMCP("PID-Component-Server")

def _generate_name(category: str) -> str:
    """Generate a name like '开关1' based on category"""
    cn_name = CATEGORY_CN_MAP.get(category, category)
    
    max_idx = 0
    pattern = re.compile(f"^{re.escape(cn_name)}(\\d+)$")
    
    for box in state.boxes:
        name = box.get("ocr_text")
        if name:
            match = pattern.match(name)
            if match:
                idx = int(match.group(1))
                if idx > max_idx:
                    max_idx = idx
    
    return f"{cn_name}{max_idx + 1}"

def _find_box_index(target_id: str) -> int:
    """Helper to find box index by ID or OCR text (shared logic)"""
    # 1. Try exact UUID match
    for i, b in enumerate(state.boxes):
        if b.get("id") == target_id:
            return i
    
    # 2. Try OCR Text Match
    target_id_upper = target_id.upper()
    for i, b in enumerate(state.boxes):
        ocr_text = b.get("ocr_text")
        if ocr_text:
            ocr_upper = ocr_text.upper()
            if ocr_upper == target_id_upper:
                return i
    # 3. Try fuzzy/partial match (if target is long enough)
    target_clean = re.sub(r'[^A-Z0-9]', '', target_id_upper)
    if len(target_clean) >= 2:
        for i, b in enumerate(state.boxes):
            ocr_text = b.get("ocr_text")
            if ocr_text:
                ocr_upper = ocr_text.upper()
                ocr_clean = re.sub(r'[^A-Z0-9]', '', ocr_upper)
                # Check if target is contained in OCR (e.g. "V101" in "VALVEV101")
                # OR OCR is contained in target (e.g. "V-101" in "VALVE V-101")
                if target_clean in ocr_clean or ocr_clean in target_clean:
                    return i
    return -1

@mcp.tool()
async def add_component(category: str, x: int, y: int, name: str = None) -> str:
    """
    在指定坐标添加一个新组件。
    :param category: 组件类别（例如："开关"、"连接器"）。
    :param x: 组件中心 X 坐标。
    :param y: 组件中心 Y 坐标。
    :param name: (可选) 组件名称/ID。
    :return: 结果消息。
    """
    # Validate category
    valid_cat = None
    # 1. Exact Key Match
    for cat in CATEGORY_KEYWORDS.keys():
        if category.lower() == cat.lower():
            valid_cat = cat
            break
    
    # 2. Keyword Match (if not exact key)
    if not valid_cat:
        for cat, keywords in CATEGORY_KEYWORDS.items():
            for kw in keywords:
                if kw.lower() in category.lower():
                    valid_cat = cat
                    break
            if valid_cat: break

    if not valid_cat:
        return f"无效的类别: {category}. 支持的类别: {', '.join(CATEGORY_KEYWORDS.keys())}"

    # Create new component
    # Default size 50x50
    width, height = 50, 50
    x1 = x - width / 2
    y1 = y - height / 2
    x2 = x + width / 2
    y2 = y + height / 2

    new_id = str(uuid.uuid4())
    new_box = {
        "id": new_id,
        "category": valid_cat,
        "score": 1.0,
        "bbox": [x1, y1, x2, y2],
        "color": CATEGORY_COLORS.get(valid_cat, '#808080'),
        "ocr_text": name if name else _generate_name(valid_cat)
    }

    state.boxes.append(new_box)
    
    final_name = new_box["ocr_text"]
    return f"已在 ({x}, {y}) 添加组件: {valid_cat} (ID: {final_name})"

@mcp.tool()
async def query_components(category: str = None, name: str = None) -> str:
    """
    查询PID图上的组件。
    :param category: 按类别过滤（例如："开关"、"连接器"）
    :param name: 按名称/ID过滤（例如："S-101"）
    :return: 匹配组件的详细列表
    """
    results = []
    for box in state.boxes:
        match = True
        if category and category.lower() not in box.get("category", "").lower():
            match = False
        if name:
            box_name = box.get("ocr_text", "") or ""
            if name.lower() not in box_name.lower() and name.lower() not in box.get("id", "").lower():
                match = False
        
        if match:
            results.append(f"- [{box.get('category')}] ID: {box.get('ocr_text') or box.get('id')}")
            
    if not results:
        return "未找到符合条件的组件。"
    return "\n".join(results)

@mcp.tool()
async def delete_component(id_or_name: str) -> str:
    """
    根据ID或名称（OCR文本）删除组件。
    :param id_or_name: 组件的ID（UUID）或名称（例如："S-101"）。
    :return: 结果消息。
    """
    idx = _find_box_index(id_or_name)
    if idx != -1:
        removed = state.boxes.pop(idx)
        name = removed.get("ocr_text") or removed.get("id")
        return f"成功删除组件: {name} ({removed.get('category')})"
    return f"未找到组件: {id_or_name}"

@mcp.tool()
async def modify_component(id_or_name: str, new_name: str = None, new_category: str = None) -> str:
    """
    修改组件的属性。
    :param id_or_name: 要修改的组件的ID或名称。
    :param new_name: 组件的新名称/ID。
    :param new_category: 新类别（例如："开关"、"连接器"）。
    :return: 结果消息。
    """
    idx = _find_box_index(id_or_name)
    if idx == -1:
        return f"未找到组件: {id_or_name}"
    
    box = state.boxes[idx]
    changes = []
    
    if new_name:
        old_name = box.get("ocr_text")
        box["ocr_text"] = new_name
        changes.append(f"名称: {old_name} -> {new_name}")
        
    if new_category:
        # Validate category
        valid_cat = None
        # 1. Exact Key Match
        for cat in CATEGORY_KEYWORDS.keys():
            if new_category.lower() == cat.lower():
                valid_cat = cat
                break
        
        # 2. Keyword Match (if not exact key)
        if not valid_cat:
            for cat, keywords in CATEGORY_KEYWORDS.items():
                for kw in keywords:
                    if kw.lower() in new_category.lower(): # Relaxed check: kw contained in new_category
                        valid_cat = cat
                        break
                if valid_cat: break

        if valid_cat:
            old_cat = box.get("category")
            box["category"] = valid_cat
            box["color"] = CATEGORY_COLORS.get(valid_cat, "#808080")
            changes.append(f"类别: {old_cat} -> {valid_cat}")
        else:
            return f"无效的类别: {new_category}. 支持的类别: {', '.join(CATEGORY_KEYWORDS.keys())}"

    if not changes:
        return "未做任何修改。"
        
    return f"已修改组件 {id_or_name}: " + ", ".join(changes)

@mcp.tool()
async def set_component_coords(id_or_name: str, x1: int, y1: int, x2: int, y2: int) -> str:
    """
    直接修改组件的坐标 (bbox)。
    :param id_or_name: 组件ID或名称
    :param x1: 左上角X
    :param y1: 左上角Y
    :param x2: 右下角X
    :param y2: 右下角Y
    :return: 结果消息
    """
    idx = _find_box_index(id_or_name)
    if idx == -1:
        return f"未找到组件: {id_or_name}"
    
    box = state.boxes[idx]
    old_bbox = box.get("bbox", [])
    box["bbox"] = [float(x1), float(y1), float(x2), float(y2)]
    
    return f"已更新组件 {id_or_name} 坐标: {old_bbox} -> {[x1, y1, x2, y2]}"

@mcp.tool()
async def move_component(id_or_name: str, dx: int = 0, dy: int = 0) -> str:
    """
    移动组件（按像素偏移）。
    :param id_or_name: 组件ID或名称
    :param dx: 水平移动距离 (正数向右，负数向左)
    :param dy: 垂直移动距离 (正数向下，负数向上)
    :return: 结果消息
    """
    idx = _find_box_index(id_or_name)
    if idx == -1:
        return f"未找到组件: {id_or_name}"
    
    box = state.boxes[idx]
    bbox = box.get("bbox", [0, 0, 0, 0])
    
    # Ensure bbox values are floats
    x1, y1, x2, y2 = [float(v) for v in bbox]
    
    new_bbox = [x1 + dx, y1 + dy, x2 + dx, y2 + dy]
    box["bbox"] = new_bbox
    
    direction_str = []
    if dx > 0: direction_str.append(f"向右 {dx}")
    elif dx < 0: direction_str.append(f"向左 {abs(dx)}")
    
    if dy > 0: direction_str.append(f"向下 {dy}")
    elif dy < 0: direction_str.append(f"向上 {abs(dy)}")
    
    move_desc = ", ".join(direction_str) if direction_str else "原地不动"
    
    return f"已移动组件 {id_or_name} {move_desc}. 新坐标: {new_bbox}"

if __name__ == "__main__":
    mcp.run(transport='stdio')
