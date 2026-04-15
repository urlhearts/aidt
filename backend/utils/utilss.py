import numpy as np
import math
from collections import deque
import cv2
from collections import defaultdict

"""
    计算两条线段中心点的距离
    line1, line2: (x1, y1, x2, y2)
"""
def distance_between_line_centers(line1, line2):
    # 计算第一条线的中心点
    center1_x = (line1[0] + line1[2]) / 2
    center1_y = (line1[1] + line1[3]) / 2
    
    # 计算第二条线的中心点
    center2_x = (line2[0] + line2[2]) / 2
    center2_y = (line2[1] + line2[3]) / 2
    
    # 计算欧几里得距离
    distance = math.sqrt((center2_x - center1_x)**2 + (center2_y - center1_y)**2)
    return distance

def nms_cpu(boxes, scores, threshold=0.5, a_threshold=0.6):
    """
    CPU版本的NMS实现
    
    Args:
        boxes: 边界框，形状为 [N, 4]，格式为 [x1, y1, x2, y2]
        scores: 每个边界框的置信度，形状为 [N]
        threshold: IOU阈值
        
    Returns:
        keep: 保留的边界框索引
    """
    if len(boxes) == 0:
        return []
    
    # 按置信度降序排序
    order = scores.argsort()[::-1]
    keep = []
    
    while order.size > 0:
        i = order[0]
        keep.append(i)
        
        if order.size == 1:
            break
            
        # 计算当前框与其他所有框的IOU
        xx1 = np.maximum(boxes[i, 0], boxes[order[1:], 0])
        yy1 = np.maximum(boxes[i, 1], boxes[order[1:], 1])
        xx2 = np.minimum(boxes[i, 2], boxes[order[1:], 2])
        yy2 = np.minimum(boxes[i, 3], boxes[order[1:], 3])
        
        w = np.maximum(0.0, xx2 - xx1)
        h = np.maximum(0.0, yy2 - yy1)
        inter = w * h
        
        area_i = (boxes[i, 2] - boxes[i, 0]) * (boxes[i, 3] - boxes[i, 1])
        area_other = (boxes[order[1:], 2] - boxes[order[1:], 0]) * \
                    (boxes[order[1:], 3] - boxes[order[1:], 1])
        
        iou = inter / (area_i + area_other - inter)
        
        # 计算交集占较小框的比例，只要有一个框被大部分包含，就过滤掉得分低的框
        aiou = inter / np.minimum(area_i, area_other)

        # 保留IOU小于阈值且AIOU小于a_threshold的框
        inds = np.where((iou <= threshold) & (aiou <= a_threshold))[0]
        
        order = order[inds + 1]
    
    return keep

def break_cross_and_t_junctions_strict(horizontal_lines, vertical_lines, break_distance=2, tolerance=8):
    """
    严格版本：避免误判交叉点
    """
    def line_intersection(hline, vline):
        """计算水平线和垂直线的交点（严格检查）"""
        h_x1, h_y, h_x2, _ = hline
        v_x, v_y1, _, v_y2 = vline
        
        # 1. 精确相交检查
        if (v_x >= h_x1 and v_x <= h_x2 and 
            h_y >= v_y1 and h_y <= v_y2):
            return ("exact", (v_x, h_y))
        
        # 2. 严格的T型连接检查（只在端点附近）
        # 上T型：垂直线下端接近水平线
        if (abs(v_y2 - h_y) <= tolerance and 
            h_x1 <= v_x <= h_x2):
            return ("T_top", (v_x, h_y))
        
        # 下T型：垂直线上端接近水平线  
        if (abs(h_y - v_y1) <= tolerance and 
            h_x1 <= v_x <= h_x2):
            return ("T_bottom", (v_x, h_y))
        
        # 左T型：水平线右端接近垂直线
        if (abs(v_x - h_x1) <= tolerance and 
            v_y1 <= h_y <= v_y2):
            return ("T_left", (v_x, h_y))
        
        # 右T型：水平线左端接近垂直线
        if (abs(h_x2 - v_x) <= tolerance and 
            v_y1 <= h_y <= v_y2):
            return ("T_right", (v_x, h_y))
        
        return None
    
    new_hor = []
    new_ver = []
    
    # 第一步：处理所有水平线
    for h_line in horizontal_lines:
        if h_line == [1664,3523,2357,3523]:
            pass
        h_x1, h_y, h_x2, _ = h_line
        
        # 找出这条水平线与所有垂直线的交点
        intersection_points = []
        for v_line in vertical_lines:
            result = line_intersection(h_line, v_line)
            if result:
                intersection_type, point = result
                intersection_points.append((point[0], intersection_type))
        
        # 如果没有交点，直接添加
        if not intersection_points:
            new_hor.append(h_line)
            continue
        
        # 按x坐标排序交点
        intersection_points.sort(key=lambda x: x[0])
        
        # 根据交点断开水平线
        current_x = h_x1
        segments_created = 0
        
        for ix, connection_type in intersection_points:
            # 创建左段
            if ix - current_x >= break_distance:
                segment = [current_x, h_y, ix - break_distance, h_y]
                new_hor.append(segment)
                segments_created += 1
                print(f"  创建水平线段: {segment}")
            
            current_x = ix + break_distance
        
        # 创建最后一段
        if h_x2 - current_x >= break_distance:
            segment = [current_x, h_y, h_x2, h_y]
            new_hor.append(segment)
            segments_created += 1
            print(f"  创建水平线段: {segment}")
        
        if segments_created == 0:
            new_hor.append(h_line)
    
    # 第二步：处理所有垂直线
    for v_line in vertical_lines:
        v_x, v_y1, _, v_y2 = v_line
        
        # 找出这条垂直线与所有水平线的交点
        intersection_points = []
        for h_line in horizontal_lines:
            result = line_intersection(h_line, v_line)
            if result:
                intersection_type, point = result
                intersection_points.append((point[1], intersection_type))
        
        # 如果没有交点，直接添加
        if not intersection_points:
            new_ver.append(v_line)
            continue
        
        # 按y坐标排序交点
        intersection_points.sort(key=lambda x: x[0])
        print(f"垂直线 {v_line} 有 {len(intersection_points)} 个连接点")
        
        # 根据交点断开垂直线
        current_y = v_y1
        segments_created = 0
        
        for iy, connection_type in intersection_points:
            # 创建上段
            if iy - current_y > break_distance:
                segment = [v_x, current_y, v_x, iy - break_distance]
                new_ver.append(segment)
                segments_created += 1
                print(f"  创建垂直线段: {segment}")
            
            current_y = iy + break_distance
        
        # 创建最后一段
        if v_y2 - current_y > break_distance:
            segment = [v_x, current_y, v_x, v_y2]
            new_ver.append(segment)
            segments_created += 1
            print(f"  创建垂直线段: {segment}")
        
        if segments_created == 0:
            new_ver.append(v_line)
    
    return new_hor, new_ver

def advanced_nms(det_results, iou_threshold=0.5, score_threshold=0.3, per_class_nms=True):
    """
    高级NMS功能
    
    Args:
        det_results: 检测结果
        iou_threshold: NMS的IOU阈值
        score_threshold: 分数阈值，低于此值的框会被过滤
        per_class_nms: 是否按类别分别进行NMS
    """
    # 提取检测信息
    boxes = []
    scores = []
    class_ids = []
    original_predictions = []
    
    for pred in det_results.object_prediction_list:
        # 先根据分数阈值过滤
        if pred.score.value < score_threshold:
            continue
            
        bbox = pred.bbox.to_xyxy()
        boxes.append([bbox[0], bbox[1], bbox[2], bbox[3]])
        scores.append(pred.score.value)
        class_ids.append(pred.category.id)
        original_predictions.append(pred)
    
    if len(boxes) == 0:
        return det_results
    
    boxes = np.array(boxes)
    scores = np.array(scores)
    class_ids = np.array(class_ids)
    
    if per_class_nms:
        # 按类别进行NMS
        unique_classes = np.unique(class_ids)
        keep_indices = []
        
        for cls in unique_classes:
            cls_mask = class_ids == cls
            cls_boxes = boxes[cls_mask]
            cls_scores = scores[cls_mask]
            cls_original_indices = np.where(cls_mask)[0]
            
            cls_keep = nms_cpu(cls_boxes, cls_scores, iou_threshold)
            keep_indices.extend(cls_original_indices[cls_keep])
    else:
        # 全局NMS（不考虑类别）
        keep_indices = nms_cpu(boxes, scores, iou_threshold)
    
    # 过滤结果
    filtered_predictions = [original_predictions[i] for i in keep_indices]
    det_results.object_prediction_list = filtered_predictions
    
    return det_results

def line_hor_ver_tilt(line):
    angle = math.atan2(line[3]-line[1], line[2]-line[0]) * 180/math.pi
    is_hor = None
    # 线段是水平
    if (angle >= -10 and angle <= 10) or (angle >= 350 and angle <= 370) or (angle >= 170 and angle <= 190) or (angle >= -190 and angle <= -170):
        is_hor = 0
    # 线段是竖直
    elif (angle >= 80 and angle <= 100) or (angle >= -100 and angle <= -80) or (angle >= 260 and angle <= 280) or (angle >= -280 and angle <= -260):
        is_hor = 1
    # 线段是倾斜
    else:
        is_hor = 2
    return is_hor

def point2point_all(point, line_list):
    dist_list = []
    for line in line_list:
        dist1 = math.sqrt(math.pow((line[0] - point[0]), 2) + math.pow((line[1] - point[1]), 2))
        dist_list.append(dist1)
        dist2 = math.sqrt(math.pow((line[2] - point[0]), 2) + math.pow((line[3] - point[1]), 2))
        dist_list.append(dist2)
     
    res = []
    for i, dist in enumerate(dist_list):
        if 0 <= dist <= 10:
            line_index = i // 2
            if line_index < len(line_list):  # 确保索引有效
                if i % 2 == 0:
                    # 连接到端点1，下一个点是端点2
                    res.append({
                        "index": line_index,
                        "dist": dist, 
                        "axis": [line_list[line_index][2], line_list[line_index][3]]
                    })
                else:
                    # 连接到端点2，下一个点是端点1
                    res.append({
                        "index": line_index,
                        "dist": dist,
                        "axis": [line_list[line_index][0], line_list[line_index][1]]
                    })
    return res

def point2point_tilt(line, line_list, anno_list):
    """
    判断斜线是否有效
    1. 是否连接到元件
    2. 是否与其他线段形成完整连接
    """
    # 1. 检查是否连接到任何元器件
    for anno in anno_list:
        bbox = anno["bbox"]
        bbox_expanded = [bbox[0]-10, bbox[1]-10, bbox[2]+10, bbox[3]+10]
        
        # 检查线段端点是否在扩展边界框内
        point1_in_bbox = (bbox_expanded[0] <= line[0] <= bbox_expanded[2] and 
                         bbox_expanded[1] <= line[1] <= bbox_expanded[3])
        point2_in_bbox = (bbox_expanded[0] <= line[2] <= bbox_expanded[2] and 
                         bbox_expanded[1] <= line[3] <= bbox_expanded[3])
        
        if point1_in_bbox or point2_in_bbox:
            return True
    
    # 2. 检查是否与其他线段形成有效连接
    left_connected = False
    right_connected = False
    
    # 计算当前线段的长度
    length = math.sqrt((line[2] - line[0])**2 + (line[3] - line[1])**2)

    if length >= 25:
        return True

    if length == 0:
        return False

    for other_line in line_list:
        # 跳过自己
        if line == other_line:
            continue
            
        # 计算四个端点之间的距离
        dist_ll = math.sqrt((other_line[0] - line[0])**2 + (other_line[1] - line[1])**2)  # 左-左
        dist_lr = math.sqrt((other_line[0] - line[2])**2 + (other_line[1] - line[3])**2)  # 左-右
        dist_rl = math.sqrt((other_line[2] - line[0])**2 + (other_line[3] - line[1])**2)  # 右-左
        dist_rr = math.sqrt((other_line[2] - line[2])**2 + (other_line[3] - line[3])**2)  # 右-右
        
        # 判断左端点连接
        if not left_connected and (dist_ll < 5 or dist_rl < 5):
            # 角度相近才认为是有效连接（斜线应该与连接线方向一致）
            #if angle_diff < math.pi/6:  # 30度以内
            left_connected = True
        
        # 判断右端点连接
        if not right_connected and (dist_lr < 5 or dist_rr < 5):
            #if angle_diff < math.pi/6:  # 30度以内
            right_connected = True
    
    # 如果两端都连接到其他线段，返回True
    return left_connected and right_connected

def point2point(point, line_list,is_hor):
    dist_list = []
    for line in line_list:
        # if is_hor:
        #     if line_hor_or_ver(line):
        #         dist1 = 99999
        #         dist_list.append(99999)
        #         dist2 = 99999
        #         dist_list.append(99999)
        #     else:
        #         dist1 = math.sqrt(math.pow((line[0] - point[0]), 2) + math.pow((line[1] - point[1]), 2))
        #         dist_list.append(dist1)
        #         dist2 = math.sqrt(math.pow((line[2] - point[0]), 2) + math.pow((line[3] - point[1]), 2))
        #         dist_list.append(dist2)
        # else:  
        #     if line_hor_or_ver(line):
        #         dist1 = math.sqrt(math.pow((line[0] - point[0]), 2) + math.pow((line[1] - point[1]), 2))
        #         dist_list.append(dist1)
        #         dist2 = math.sqrt(math.pow((line[2] - point[0]), 2) + math.pow((line[3] - point[1]), 2))
        #         dist_list.append(dist2)
        #     else:
        #         dist1 = 99999
        #         dist_list.append(99999)
        #         dist2 = 99999
        #         dist_list.append(99999)
        dist1 = math.sqrt(math.pow((line[0] - point[0]), 2) + math.pow((line[1] - point[1]), 2))
        dist_list.append(dist1)
        dist2 = math.sqrt(math.pow((line[2] - point[0]), 2) + math.pow((line[3] - point[1]), 2))
        dist_list.append(dist2)
    ind = dist_list.index(min(dist_list))
    if ind % 2 ==0:
        return ind // 2, min(dist_list), [line_list[ind//2][2],line_list[ind//2][3]]    # 返回索引，距离，另一头点坐标
    else:
        return ind // 2, min(dist_list), [line_list[ind//2][0],line_list[ind//2][1]]  # 返回索引，距离，另一头点坐标

def point2line(point, line_list, is_hor):
    dist_list = []
    if is_hor: # 如果是水平线
        for line in line_list:
            # import pdb;pdb.set_trace()
            angle = math.atan2(line[3]-line[1], line[2]-line[0]) * 180/math.pi
            # 线段是水平，直接距离最大
            if (angle >= -1 and angle <= 1) or (angle >= 359 and angle <= 361) or (angle >= 179 and angle <= 181) or (angle >= -181 and angle <= -179): 
                dist = 99999
            # 线段是竖直，计算距离
            elif (angle >= 89 and angle <= 91) or (angle >= -91 and angle <= -89) or (angle >= 269 and angle <= 271) or (angle >= -271 and angle <= -269):
                # 点在线段范围里
                if point[1] > line[1]+5 and point[1] < line[3]-5:
                    dist = np.linalg.norm(np.cross(np.array(line[2::]) - np.array(line[:2]), np.array(line[:2]) - np.array(point))) / np.linalg.norm(np.array(line[2::]) - np.array(line[:2]))
                # 点在线段范围外
                else:
                    dist = 99999
            dist_list.append(dist)
    else:  # 如果是竖直线
        for line in line_list:
            angle = math.atan2(line[3]-line[1], line[2]-line[0]) * 180/math.pi
            # 线段是水平，计算距离
            if (angle >= -1 and angle <= 1) or (angle >= 359 and angle <= 361) or (angle >= 179 and angle <= 181) or (angle >= -181 and angle <= -179):
                # 点在线段范围里
                if point[0] > line[0]+5 and point[0] < line[2]-5:
                    dist = np.linalg.norm(np.cross(np.array(line[2::]) - np.array(line[:2]), np.array(line[:2]) - np.array(point))) / np.linalg.norm(np.array(line[2::]) - np.array(line[:2]))
                # 点在线段范围外
                else:
                    dist = 99999
            # 线段是竖直，直接距离最大
            elif (angle >= 89 and angle <= 91) or (angle >= -91 and angle <= -89) or (angle >= 269 and angle <= 271) or (angle >= -271 and angle <= -269):
                dist = 99999
            dist_list.append(dist)
    return dist_list.index(min(dist_list)), min(dist_list)

def point2bbox(point, anno_list, f_is_hor):
    """
    -----------line1---------
    |                       |
    |                       |
    l                       l
    i                       i
    n                       n
    e                       e
    2                       4
    |                       |
    |                       |
    -----------line3---------
    """
    point = np.array(point)
    dist_list = []
    for anno in anno_list:
        bbox = anno["bbox"][0], anno["bbox"][1], anno["bbox"][2], anno["bbox"][3]
        line1 = np.array([bbox[0], bbox[1], bbox[2], bbox[1]])
        line2 = np.array([bbox[0], bbox[1], bbox[0], bbox[3]])
        line3 = np.array([bbox[0], bbox[3], bbox[2], bbox[3]])
        line4 = np.array([bbox[2], bbox[1], bbox[2], bbox[3]])
        if (point[0] > bbox[0]-15 and point[0] < bbox[2]+15) and (point[1] > bbox[1]-15 and point[1] < bbox[3]+15):
            if f_is_hor==0:
                dist1 = 9999
                dist3 = 9999
                dist2 = np.linalg.norm(np.cross(line2[2::] - line2[:2], line2[:2] - point)) / np.linalg.norm(line2[2::] - line2[:2])
                dist4 = np.linalg.norm(np.cross(line4[2::] - line4[:2], line4[:2] - point)) / np.linalg.norm(line4[2::] - line4[:2])
            elif f_is_hor==1:
                dist2 = 9999
                dist1 = np.linalg.norm(np.cross(line1[2::] - line1[:2], line1[:2] - point)) / np.linalg.norm(line1[2::] - line1[:2])
                dist3 = np.linalg.norm(np.cross(line3[2::] - line3[:2], line3[:2] - point)) / np.linalg.norm(line3[2::] - line3[:2])
                dist4 = 9999
            else:
                dist2 = np.linalg.norm(np.cross(line2[2::] - line2[:2], line2[:2] - point)) / np.linalg.norm(line2[2::] - line2[:2])
                dist1 = np.linalg.norm(np.cross(line1[2::] - line1[:2], line1[:2] - point)) / np.linalg.norm(line1[2::] - line1[:2])
                dist3 = np.linalg.norm(np.cross(line3[2::] - line3[:2], line3[:2] - point)) / np.linalg.norm(line3[2::] - line3[:2])
                dist4 = np.linalg.norm(np.cross(line4[2::] - line4[:2], line4[:2] - point)) / np.linalg.norm(line4[2::] - line4[:2])
            dist_list.append(min(dist1,dist2,dist3,dist4))
        else:
            dist_list.append(99999)
    if len(dist_list) == 0:
        return None,None
    return dist_list.index(min(dist_list)),min(dist_list)

def filter_line_tilt(new_part):
        if not new_part:
            return []
        
        filter_part = []
        removed = set()
        
        for i in range(len(new_part)):

            if i in removed:
                continue

            condition3 = math.sqrt(math.pow(new_part[i][0] - new_part[i][2],2) + math.pow(new_part[i][1] - new_part[i][3],2)) 
            if condition3 < 10:
                removed.add(i)
                continue
                
            for j in range(len(new_part)):
                if i == j or j in removed:
                    continue
                    
                line1 = new_part[i]
                line2 = new_part[j]
                
                dist = distance_between_line_centers(line1, line2)
                
                condition1 = (abs(line1[0] - line2[0]) < 12 and abs(line1[1] - line2[1]) < 12 and abs(line1[2] - line2[2]) and abs(line1[3] - line2[3])) #or (abs(line1[0] - line2[1]) < 12 and abs(line1[1] - line2[0]) < 12)
                condition2 = dist < 8
                
                # 如果line2应该被移除
                if condition1 or condition2:
                    removed.add(j)
        
        for i in range(len(new_part)):
            if i not in removed:
                filter_part.append(new_part[i])
        
        return filter_part
    
def concat_lines_hor(new_part):
    if not new_part:
        return [], 0
    
    count = 0
    filter_lines = []
    used = [False] * len(new_part)
    
    for i in range(len(new_part)):
        if used[i]:
            continue
            
        connected = False
        for j in range(i+1, len(new_part)):
            if used[j]:
                continue
            
            x1_i, y1_i, x2_i, y2_i = new_part[i]  # 线段i: (x1,y1,x2,y2)
            x1_j, y1_j, x2_j, y2_j = new_part[j]  # 线段j: (x1,y1,x2,y2)
            
            # 检查是否可以连接（水平线y1应该等于y2）
            # 情况1：i的右端(x2) 连接 j的左端(x1)
            if (0 <= x2_i - x1_j < 20 or  0 >= x2_i - x1_j > -7) and ( # X方向间隔小
                abs(y1_i - y1_j) <= 8):    # Y坐标对齐
                
                # 创建连接后的线段
                connected_line = [
                    min(x1_i, x1_j),  # 最小X
                    y1_i,              # Y坐标（取i的Y）
                    max(x2_i, x2_j),  # 最大X
                    y1_i               # Y坐标
                ]
                filter_lines.append(connected_line)
                used[j] = True
                connected = True
                count += 1
                break
                
            # 情况2：i的左端(x1) 连接 j的右端(x2)
            elif (0 >= x1_i - x2_j > -20 or 7 > x1_i - x2_j >= 0) and (
                  abs(y1_i - y1_j) <= 8):
                
                connected_line = [
                    min(x1_i, x1_j),
                    y1_i,
                    max(x2_i, x2_j),
                    y1_i
                ]
                filter_lines.append(connected_line)
                used[j] = True
                connected = True
                count += 1
                break
        
        if not connected:
            filter_lines.append(new_part[i])
        
        used[i] = True
    
    return filter_lines, count


def concat_lines_ver(new_part):
    if not new_part:
        return [], 0
    
    count = 0
    filter_lines = []
    used = [False] * len(new_part)
    
    for i in range(len(new_part)):
        if used[i]:
            continue
            
        connected = False
        for j in range(i+1, len(new_part)):
            if used[j]:
                continue
            
            x1_i, y1_i, x2_i, y2_i = new_part[i]  # 线段i: (x1,y1,x2,y2)
            x1_j, y1_j, x2_j, y2_j = new_part[j]  # 线段j: (x1,y1,x2,y2)
            
            # 检查是否可以连接（垂直线x1应该等于x2）
            # 情况1：i的下端(y2) 连接 j的上端(y1)
            if (0 <= (y2_i - y1_j) < 20 or 0 >= (y2_i - y1_j) > -7) and ( # Y方向间隔小
                abs(x1_i - x1_j) <= 8):    # X坐标对齐
                
                connected_line = [
                    x1_i,                    # X坐标
                    min(y1_i, y1_j),         # 最小Y
                    x1_i,                    # X坐标
                    max(y2_i, y2_j)          # 最大Y
                ]
                filter_lines.append(connected_line)
                used[j] = True
                connected = True
                count += 1
                break
                
            # 情况2：i的上端(y1) 连接 j的下端(y2)
            elif (0 >= (y1_i - y2_j) > -20 or 0 <= (y1_i - y2_j) < 7) and (
                  abs(x1_i - x1_j) <= 8):
                
                connected_line = [
                    x1_i,
                    min(y1_i, y1_j),
                    x1_i,
                    max(y2_i, y2_j)
                ]
                filter_lines.append(connected_line)
                used[j] = True
                connected = True
                count += 1
                break
        
        if not connected:
            filter_lines.append(new_part[i])
        
        used[i] = True
    
    return filter_lines, count

class Solution:
    def combine(self, start,f, copy_final_list, copy_anno_list,f_is_hor):
        result = []
        path = [{"line": [f[0], f[1], f[2], f[3]]}]
        visited_lines = set()
        visited_lines.add(tuple([f[0], f[1], f[2], f[3]]))

        visited_components = set()
        
        self.dfs_explore_all(start,f_is_hor, copy_final_list, copy_anno_list, 
                            path, result, visited_lines, visited_components)
        return result
    
    def dfs_explore_all(self, point, f_is_hor,lines, components, 
                       current_path, result, visited_lines, visited_components):
        """
        完全探索所有可能的连接
        直到没有任何可连接的东西
        """
        # 检查元器件连接
        comp_idx, dist = point2bbox(point, components, f_is_hor)
        has_component = False
        
        if comp_idx is not None and dist < 15 and comp_idx not in visited_components:
            has_component = True
            
            # 保存包含元器件的路径
            component_info = {
                "bbox": [
                    int(components[comp_idx]["bbox"][0]),
                    int(components[comp_idx]["bbox"][1]),
                    int(components[comp_idx]["bbox"][2]),
                    int(components[comp_idx]["bbox"][3])
                ],
                "catgory": components[comp_idx]["catgory"],
                "type": "component"
            }
            
            full_path = current_path + [component_info]
            result.append(full_path)
            
            # 标记元器件为已访问
            new_visited_components = visited_components.copy()
            new_visited_components.add(comp_idx)
            
            # 可以从元器件继续搜索
            # 获取元器件的其他连接点
            bbox = components[comp_idx]["bbox"]
            exit_points = self.get_component_exits(bbox, point, lines)
            
            for exit_point,f,f_is_hor in exit_points:
                self.dfs_explore_all(exit_point, f_is_hor ,lines, components,
                                   full_path + [{"line":[f[0],f[1],f[2],f[3]]}], result, 
                                   visited_lines.copy(), new_visited_components)

        # 查找线段连接
        connections = point2point_all(point, lines)
        has_lines = False
        
        # 过滤已访问线段
        valid_conns = []
        for conn in connections:
            line_idx = conn["index"]
            if line_idx < len(lines):
                line = lines[line_idx]
                if tuple(line) not in visited_lines:
                    valid_conns.append(conn)
                    has_lines = True
        
        # 如果没有元器件也没有线段，保存当前路径
        if not has_component and not has_lines:
            if current_path:
                result.append(current_path.copy())
            return
        
        # 探索所有线段连接
        for conn in valid_conns:
            line_idx = conn["index"]
            line = lines[line_idx]
            next_point = conn["axis"]
            
            # 创建线段信息
            line_info = {
                "line": line,
                "type": "line",
                "line_idx": line_idx
            }
            f_is_hor = line_hor_ver_tilt(line)
            new_path = current_path + [line_info]
            new_visited_lines = visited_lines.copy()
            new_visited_lines.add(tuple(line))
            
            # 移除当前线段
            remaining_lines = [l for l in lines if tuple(l) != tuple(line)]
            
            # 继续搜索
            self.dfs_explore_all(next_point, f_is_hor,remaining_lines, components,
                               new_path, result, new_visited_lines, visited_components.copy())
    
    def get_component_exits(self, bbox, entry_point,final_list):
        """获取元器件的出口点"""
        bbox_x1, bbox_y1, bbox_x2, bbox_y2 = bbox
        zhong = ((bbox_x1 + bbox_x2) / 2, (bbox_y1 + bbox_y2) / 2)
        exits = []
        for f in final_list:
            if (f[1] > bbox_y1 and f[1] < bbox_y2) and ((abs(f[2] - bbox_x1) < 10) or (abs(f[0] - bbox_x2) < 10)) or \
               (f[0] > bbox_x1 and f[0] < bbox_x2) and ((abs(f[3] - bbox_y1) < 10) or (abs(f[1] - bbox_y2) < 10)) :
                tmp_per = []
                #tmp_per.append({"line":[f[0], f[1], f[2], f[3]]})
                if abs(zhong[0] - f[0]) + abs(zhong[1] - f[1]) < abs(zhong[0] - f[2]) + abs(zhong[1] - f[3]):
                    start = (f[2], f[3])
                else:
                    start = (f[0], f[1])
                f_is_hor = line_hor_ver_tilt(f)
                if (f[0], f[1]) != entry_point and (f[2], f[3]) != entry_point:
                    exits.append([start,f,f_is_hor])
        return exits

def compute_line_dist(line1,line2,angle_threshold=10,distance_threshold=20):
    x1_i, y1_i, x2_i, y2_i = line1
    x1_j, y1_j, x2_j, y2_j = line2
    angle1 = math.atan2(y2_i - y1_i, x2_i - x1_i) if (x2_i - x1_i) != 0 else math.pi/2
    angle2 = math.atan2(y2_j - y1_j, x2_j - x1_j) if (x2_j - x1_j) != 0 else math.pi/2
    angle_diff = abs(angle1 - angle2)
    # 归一化角度差
    if angle_diff > math.pi:
        angle_diff = 2*math.pi - angle_diff
    
    condition5 = False
    if angle_diff < math.radians(angle_threshold):
        # 计算两条平行线段之间的距离
        # 简单方法：计算投影距离
        mid_i = ((x1_i + x2_i)/2, (y1_i + y2_i)/2)
        mid_j = ((x1_j + x2_j)/2, (y1_j + y2_j)/2)
        
        # 方向向量
        dx = x2_i - x1_i
        dy = y2_i - y1_i
        
        # 计算垂直距离（点到直线的距离）
        if dx == 0:  # 垂直线
            dist = abs(mid_j[0] - mid_i[0])
        elif dy == 0:  # 水平线
            dist = abs(mid_j[1] - mid_i[1])
        else:
            # 直线方程: (y - y1) = k(x - x1)
            # 点到直线距离公式
            k = dy / dx
            A = k
            B = -1
            C = y1_i - k * x1_i
            dist = abs(A * mid_j[0] + B * mid_j[1] + C) / math.sqrt(A*A + B*B)
        
        condition5 = (dist < distance_threshold)
        return condition5
    
    return condition5

def filter_line_hor(new_part):
    """
    过滤水平线段，移除重叠、接近或包含的线段
    
    参数:
        new_part: 待过滤的线段列表，每个元素为 [x1, y1, x2, y2]
    
    返回:
        list: 过滤后的线段列表
    """
    # 如果输入列表为空，直接返回空列表
    if not new_part:
        return []
    
    # 初始化过滤后的列表和已移除线段的索引集合
    filter_part = []
    removed = set()
    
    # 遍历所有线段
    for i in range(len(new_part)):
        # 计算当前线段i的长度（水平方向的长度）
        
        # 如果当前线段i已被标记为移除，跳过处理
        if i in removed:
            continue
        
        length1 = abs(new_part[i][2] - new_part[i][0])
        
        # 将当前线段i与其他所有线段j进行比较
        for j in range(len(new_part)):
            # 跳过自身比较和已标记移除的线段
            if i == j or j in removed:
                continue
                
            # 获取两条线段的坐标
            line1 = new_part[i]
            line2 = new_part[j]
            # 计算线段j的长度（水平方向的长度）
            length2 = abs(new_part[j][2] - new_part[j][0])
            
            # 计算两条线段中心点之间的距离
            dist = distance_between_line_centers(line1, line2)
            
            # 条件1: 两条线段的起点坐标在6像素范围内接近
            condition1 = (abs(line1[0] - line2[0]) < 6 and abs(line1[1] - line2[1]) < 6)
            # 条件2: 两条线段的终点坐标在6像素范围内接近
            condition2 = (abs(line1[2] - line2[2]) < 6 and abs(line1[3] - line2[3]) < 6)
            # 条件3: 两条线段中心点距离小于5像素
            condition3 = dist < 5
            # 条件4: 线段j的x范围包含在线段i的x范围内，且y坐标接近
            condition4 = (line1[0] < line2[0] and line1[2] > line2[2] and abs(line1[1] - line2[1]) < 10)
            
            # 条件5: 线段i完全包含线段j（水平方向）且两条线段平行接近
            condition5 = False
            # 检查线段i是否在水平方向上包含线段j
            if abs(line1[0] - line2[0]) < 10 and abs(line1[2] - line2[2]) < 10:
                # 计算两条线段是否平行且在阈值范围内
                condition5 = compute_line_dist(line1, line2, angle_threshold=10, distance_threshold=3)
            
            # 判断是否需要移除线段j
            # 如果满足任一条件（重叠、接近或包含）且线段j长度小于等于线段i长度
            if (condition1 or condition2 or condition3 or condition4 or condition5) and (length2 <= length1):
                # 将线段j标记为移除
                removed.add(j)
    
    # 收集所有未被移除的线段到过滤后的列表中
    for i in range(len(new_part)):
        if i not in removed:
            filter_part.append(new_part[i])
    
    # 返回过滤后的线段列表
    return filter_part
    
def filter_line_ver(new_part):
    if not new_part:
        return []
    
    filter_part = []
    removed = set()
    
    for i in range(len(new_part)):

        if i in removed:
            continue
            
        length1 = abs(new_part[i][3] - new_part[i][1]) #math.sqrt(abs(new_part[i][2] - new_part[i][0])**2 + abs(new_part[i][3] - new_part[i][1])**2)
        
        for j in range(len(new_part)):

            if i == j or j in removed:
                continue
                
            line1 = new_part[i]  # 格式: [x1, y1, x2, y2]
            line2 = new_part[j]
            length2 = abs(new_part[j][3] - new_part[j][1]) #math.sqrt(abs(new_part[j][2] - new_part[j][0])**2 + abs(new_part[j][3] - new_part[j][1])**2)
            
            # 计算垂直线段的中心点距离
            dist = distance_between_line_centers(line1, line2)
            
            # 垂直线段的判断条件（基于x坐标）
            condition1 = (abs(line1[0] - line2[0]) < 6 and abs(line1[1] - line2[1]) < 6)  # 起点相近
            condition2 = (abs(line1[2] - line2[2]) < 6 and abs(line1[3] - line2[3]) < 6)  # 终点相近
            condition3 = dist < 5  # 中心点距离很近
            condition4 = (line1[1] < line2[1] and line1[3] > line2[3] and abs(line1[0] - line2[0]) < 10)  # 线段1被线段2包含

            condition5 = False
            if line1[1] <= line2[1] and line1[3] >= line2[3]:
                condition5 = compute_line_dist(line1,line2,angle_threshold=10,distance_threshold=5)

            if (condition1 or condition2 or condition3 or condition4 or condition5) and (length2 <= length1):
                removed.add(j)
    
    for i in range(len(new_part)):
        if i not in removed:
            filter_part.append(new_part[i])
    
    return filter_part

def enhance_black_lines(image):
    # 1. 反色（使黑线变白，背景变黑）
    inverted = cv2.bitwise_not(image)
    
    # 2. 增强对比度
    alpha = 2.0  # 对比度增强系数 (1.0-3.0)
    beta = 0     # 亮度调整
    
    enhanced = cv2.convertScaleAbs(inverted, alpha=alpha, beta=beta)
    
    # 3. 可选：再次反色恢复原样
    # final = cv2.bitwise_not(enhanced)
    
    return enhanced

def filter_paths_with_components_only(paths):
        """过滤只包含元器件的路径（可选）"""
        filtered_paths = []
        for path in paths:
            # 检查路径中是否至少有一个元器件
            has_component = any(item.get("type") == "component" for item in path)
            if has_component:
                filtered_paths.append(path)
        return filtered_paths

def detect_lines_logic(image, anno_list):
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
    img_thresh = cv2.adaptiveThreshold(
        gray, 
        255, 
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
        cv2.THRESH_BINARY_INV, 
        15, 
        10
    )
    # _, img_thresh = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)
    
    skeleton = cv2.ximgproc.thinning(img_thresh, cv2.ximgproc.THINNING_ZHANGSUEN)
    
    lsd = cv2.createLineSegmentDetector(0, quant=0.5,scale=1.2)
    lines = lsd.detect(skeleton)[0]
    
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
                
    # Filter and merge lines
    tilt = filter_line_tilt(tilt)
    sort_line_hor = sorted(line_hor, key=lambda x: x[1])
    sort_line_ver = sorted(line_ver, key=lambda x: x[0])
    
    sort_line_hor, sort_line_ver = break_cross_and_t_junctions_strict(sort_line_hor, sort_line_ver)
    
    final_list_hor = filter_line_hor(sort_line_hor)
    final_list_ver = filter_line_ver(sort_line_ver)
    
    while True:
        final_list_hor,count = concat_lines_hor(final_list_hor)
        final_list_ver,count1 = concat_lines_ver(final_list_ver)
        if count == 0 and count1 == 0:
            break


    # Filter tilt lines
    a_list = final_list_hor + final_list_ver
    f_list = []
    for i in tilt:
        if point2point_tilt(i, a_list, anno_list):
            f_list.append(i)
            
    # Apply extension/merging to tilt lines
    f_list = extend_tilt_lines(f_list, final_list_hor, final_list_ver, anno_list)
            
    return f_list + a_list

def extend_tilt_lines(tilt_lines, horizontal_lines, vertical_lines, anno_list, threshold=8):
    """
    将斜线端点贴近直线时连接到直线上，贴近元器件时连接到元器件边缘
    """
    extended_tilt_lines = [line.copy() for line in tilt_lines]
    bboxes = [anno.get("bbox") for anno in anno_list if anno.get("bbox")]
    
    def point_dist_to_segment(px, py, x1, y1, x2, y2):
        l2 = (x2 - x1)**2 + (y2 - y1)**2
        if l2 == 0: return math.hypot(px - x1, py - y1), x1, y1
        t = ((px - x1)*(x2 - x1) + (py - y1)*(y2 - y1)) / l2
        t = max(0, min(1, t))
        proj_x = x1 + t * (x2 - x1)
        proj_y = y1 + t * (y2 - y1)
        return math.hypot(px - proj_x, py - proj_y), proj_x, proj_y

    def point_dist_to_bbox(px, py, bbox):
        bx1, by1, bx2, by2 = bbox
        dx = max(bx1 - px, 0, px - bx2)
        dy = max(by1 - py, 0, py - by2)
        
        # 如果在内部
        if dx == 0 and dy == 0:
            # 找到最近的边界
            dist_left = px - bx1
            dist_right = bx2 - px
            dist_top = py - by1
            dist_bottom = by2 - py
            min_dist = min(dist_left, dist_right, dist_top, dist_bottom)
            if min_dist == dist_left: return 0, bx1, py
            elif min_dist == dist_right: return 0, bx2, py
            elif min_dist == dist_top: return 0, px, by1
            else: return 0, px, by2

        # 外部到边界的投影点
        proj_x = px
        proj_y = py
        if px < bx1: proj_x = bx1
        elif px > bx2: proj_x = bx2
        if py < by1: proj_y = by1
        elif py > by2: proj_y = by2
        
        return math.hypot(dx, dy), proj_x, proj_y

    for i, t_line in enumerate(extended_tilt_lines):
        x1, y1, x2, y2 = t_line
        
        for pt_idx, (px, py) in enumerate([(x1, y1), (x2, y2)]):
            best_dist = threshold + 1
            best_proj = None
            
            # 1. 检查元器件
            for bbox in bboxes:
                dist, proj_x, proj_y = point_dist_to_bbox(px, py, bbox)
                if dist < best_dist:
                    best_dist = dist
                    best_proj = (proj_x, proj_y)
            
            # 2. 检查水平线
            for h_line in horizontal_lines:
                hx1, hy, hx2, _ = h_line
                dist, proj_x, proj_y = point_dist_to_segment(px, py, hx1, hy, hx2, hy)
                if dist < best_dist:
                    best_dist = dist
                    best_proj = (proj_x, proj_y)
                    
            # 3. 检查垂直线
            for v_line in vertical_lines:
                vx, vy1, _, vy2 = v_line
                dist, proj_x, proj_y = point_dist_to_segment(px, py, vx, vy1, vx, vy2)
                if dist < best_dist:
                    best_dist = dist
                    best_proj = (proj_x, proj_y)
            
            if best_proj is not None:
                if pt_idx == 0:
                    extended_tilt_lines[i][0] = best_proj[0]
                    extended_tilt_lines[i][1] = best_proj[1]
                else:
                    extended_tilt_lines[i][2] = best_proj[0]
                    extended_tilt_lines[i][3] = best_proj[1]
                    
    return extended_tilt_lines

def extend_lines_to_intersect(horizontal_lines, vertical_lines, threshold=4):
    """
    将接近相交的水平和垂直线延伸到同一个交点
    
    参数：
    threshold: 最大延伸距离阈值，避免过度延伸
    """
    
    # 创建副本，避免修改原始数据
    hor_lines = [line.copy() for line in horizontal_lines]
    ver_lines = [line.copy() for line in vertical_lines]
    
    for h_idx, h_line in enumerate(hor_lines):
        # 水平线: [x1, y, x2, y]
        h_y = h_line[1]
        h_x1 = min(h_line[0], h_line[2])  # 左端点x
        h_x2 = max(h_line[0], h_line[2])  # 右端点x
        
        for v_idx, v_line in enumerate(ver_lines):
            # 垂直线: [x, y1, x, y2]
            v_x = v_line[0]
            v_y1 = min(v_line[1], v_line[3])  # 上端点y
            v_y2 = max(v_line[1], v_line[3])  # 下端点y
            
            # 检查是否可能相交（扩展后）
            # 条件：水平线的Y在垂直线的Y范围内，或垂直线接近水平线
            y_overlap = (h_y >= v_y1 - threshold and h_y <= v_y2 + threshold)
            x_overlap = (v_x >= h_x1 - threshold and v_x <= h_x2 + threshold)
            
            if y_overlap and x_overlap:
                # 计算水平线需要延伸的距离（到垂直线X坐标） 
                dist_to_vx_h = abs(v_x - h_x1) if abs(v_x - h_x1) < threshold else abs(v_x - h_x2)
                
                # 计算垂直线需要延伸的距离（到水平线Y坐标）
                dist_to_hy_v = abs(h_y - v_y1) if abs(h_y - v_y1) < threshold else abs(h_y - v_y2)
                
                # 如果距离小于阈值，就延伸到交点
                if dist_to_vx_h <= threshold or dist_to_hy_v <= threshold:
                    # 交点坐标
                    intersect_x = v_x
                    intersect_y = h_y
                    
                    # 延伸水平线到交点
                    if intersect_x < h_x1:
                        hor_lines[h_idx][0] = intersect_x  # 向左延伸
                        hor_lines[h_idx][2] = hor_lines[h_idx][2]
                    elif intersect_x > h_x2:
                        hor_lines[h_idx][2] = intersect_x  # 向右延伸
                        hor_lines[h_idx][0] = hor_lines[h_idx][0]
                    # 如果交点在线段中间，不需要移动端点，但确保端点包含交点
                    elif h_x1 <= intersect_x <= h_x2:
                        # 已经相交，不需要延伸
                        pass
                    
                    # 延伸垂直线到交点
                    if intersect_y < v_y1:
                        ver_lines[v_idx][1] = intersect_y  # 向上延伸
                        ver_lines[v_idx][3] = ver_lines[v_idx][3]
                    elif intersect_y > v_y2:
                        ver_lines[v_idx][3] = intersect_y  # 向下延伸
                        ver_lines[v_idx][1] = ver_lines[v_idx][1]
                    # 如果交点在线段中间
                    elif v_y1 <= intersect_y <= v_y2:
                        # 已经相交，不需要延伸
                        pass
    
    return hor_lines, ver_lines

def extend_lines_to_components(horizontal_lines, vertical_lines, anno_list, threshold=8):
    
    """
    将线段两端延伸到元器件边缘，消除间隙
    
    参数:
    horizontal_lines: 水平线段列表 [[x1, y, x2, y], ...]
    vertical_lines: 垂直线段列表 [[x, y1, x, y2], ...]
    anno_list: 元器件列表 [{"bbox": [x1, y1, x2, y2], ...}, ...]
    threshold: 延伸阈值，默认20像素
    """
    hor_lines = [line.copy() for line in horizontal_lines]
    ver_lines = [line.copy() for line in vertical_lines]
    
    # 提取元器件bbox
    bboxes = [anno.get("bbox") for anno in anno_list if anno.get("bbox")]
    
    if not bboxes:
        return hor_lines, ver_lines
    
    # 1. 处理水平线：只延伸到元器件左右边缘
    for i, line in enumerate(hor_lines):
        # line: [x1, y, x2, y]
        x1, y, x2, _ = line
        # 确保 x1 < x2
        if x1 > x2:
            x1, x2 = x2, x1
            
        # 对于水平线，我们关注：
        # 左端点(x1)可能向左延伸到元器件的右边缘
        # 右端点(x2)可能向右延伸到元器件的左边缘
        
        best_left = None   # 向左延伸的最佳目标
        best_right = None  # 向右延伸的最佳目标
        min_left_dist = threshold + 1
        min_right_dist = threshold + 1
        
        for bbox in bboxes:
            bx1, by1, bx2, by2 = bbox
            
            # 检查Y轴是否有重叠（线段在元器件高度范围内）
            if not (by1 - threshold/2 <= y <= by2 + threshold/2):
                continue
                
            # 1. 检查是否可以向"左"延伸到元器件的"右边缘" (bx2)
            # 元器件在左边且右边缘接近线段的左端点
            if bx2 <= x1:
                distance = x1 - bx2
                if distance <= threshold and distance < min_left_dist:
                    min_left_dist = distance
                    best_left = bx2
            
            # 2. 检查是否可以向"右"延伸到元器件的"左边缘" (bx1)
            # 元器件在右边且左边缘接近线段的右端点
            if bx1 >= x2:
                distance = bx1 - x2
                if distance <= threshold and distance < min_right_dist:
                    min_right_dist = distance
                    best_right = bx1
        
        # 更新线段端点
        if best_left is not None:
            # 向左延伸
            if hor_lines[i][0] < hor_lines[i][2]:
                hor_lines[i][0] = best_left  # 更新左端点
            else:
                hor_lines[i][2] = best_left  # 更新左端点
        
        if best_right is not None:
            # 向右延伸
            if hor_lines[i][0] < hor_lines[i][2]:
                hor_lines[i][2] = best_right  # 更新右端点
            else:
                hor_lines[i][0] = best_right  # 更新右端点

    # 2. 处理垂直线：只延伸到元器件上下边缘
    for i, line in enumerate(ver_lines):
        # line: [x, y1, x, y2]
        x, y1, _, y2 = line
        # 确保 y1 < y2
        if y1 > y2:
            y1, y2 = y2, y1
            
        # 对于垂直线，我们关注：
        # 上端点(y1)可能向上延伸到元器件的下边缘
        # 下端点(y2)可能向下延伸到元器件的上边缘
        
        best_top = None    # 向上延伸的最佳目标
        best_bottom = None # 向下延伸的最佳目标
        min_top_dist = threshold + 1
        min_bottom_dist = threshold + 1
        
        for bbox in bboxes:
            bx1, by1, bx2, by2 = bbox
            
            # 检查X轴是否有重叠（线段在元器件宽度范围内）
            if not (bx1 - threshold/2 <= x <= bx2 + threshold/2):
                continue
                
            # 1. 检查是否可以向"上"延伸到元器件的"下边缘" (by2)
            # 元器件在上方且下边缘接近线段的上端点
            if by2 <= y1:
                distance = y1 - by2
                if distance <= threshold and distance < min_top_dist:
                    min_top_dist = distance
                    best_top = by2
            
            # 2. 检查是否可以向"下"延伸到元器件的"上边缘" (by1)
            # 元器件在下方且上边缘接近线段的下端点
            if by1 >= y2:
                distance = by1 - y2
                if distance <= threshold and distance < min_bottom_dist:
                    min_bottom_dist = distance
                    best_bottom = by1
        
        # 更新线段端点
        if best_top is not None:
            # 向上延伸
            if ver_lines[i][1] < ver_lines[i][3]:
                ver_lines[i][1] = best_top    # 更新上端点
            else:
                ver_lines[i][3] = best_top    # 更新上端点
        
        if best_bottom is not None:
            # 向下延伸
            if ver_lines[i][1] < ver_lines[i][3]:
                ver_lines[i][3] = best_bottom # 更新下端点
            else:
                ver_lines[i][1] = best_bottom # 更新下端点
                
    return hor_lines, ver_lines
  
def filter_bbox_edges(horizontal_lines, vertical_lines, anno_list, ocr_list,  threshold=8):
    """
    简单版本：过滤掉在元器件边界附近的直线
    """
    filtered_lines_hor = []
    filtered_lines_ver = []
    
    for line in horizontal_lines:
        x1, y1, x2, y2 = line
        distance = math.sqrt((x2 - x1)**2 + (y2 - y1)**2)
        keep_line = True
        
        for anno in anno_list:
            bbox = anno["bbox"]
            bx1, by1, bx2, by2 = bbox
            
            # 扩展的bbox
            bbox_expanded = [
                bx1 - threshold, 
                by1 - threshold, 
                bx2 + threshold, 
                by2 + threshold
            ]
            
            # 检查直线端点是否在bbox边界上
            is_top_edge = (abs(y1 - by1) <= threshold and abs(y2 - by1) <= threshold and 
                          bx1 - threshold <= min(x1, x2) <= max(x1, x2) <= bx2 + threshold)
            
            is_bottom_edge = (abs(y1 - by2) <= threshold and abs(y2 - by2) <= threshold and 
                             bx1 - threshold <= min(x1, x2) <= max(x1, x2) <= bx2 + threshold)
            
            is_left_edge = (abs(x1 - bx1) <= threshold and abs(x2 - bx1) <= threshold and 
                           by1 - threshold <= min(y1, y2) <= max(y1, y2) <= by2 + threshold)
            
            is_right_edge = (abs(x1 - bx2) <= threshold and abs(x2 - bx2) <= threshold and 
                            by1 - threshold <= min(y1, y2) <= max(y1, y2) <= by2 + threshold)
            
            # 如果是bbox的边，则过滤掉
            if is_top_edge or is_bottom_edge or is_left_edge or is_right_edge :
                keep_line = False
                print("过滤掉线段：",[x1, y1, x2, y2],"元器件坐标：",[bx1, by1, bx2, by2])
                break


        for i in ocr_list:
            bx1, by1, bx2, by2 = i
            
            # 扩展的bbox
            bbox_expanded = [
                bx1 - threshold, 
                by1 - threshold, 
                bx2 + threshold, 
                by2 + threshold
            ]
            
            # 检查直线端点是否在bbox边界上
            is_top_edge = (abs(y1 - by1) <= threshold and abs(y2 - by1) <= threshold and 
                          bx1 - threshold <= min(x1, x2) <= max(x1, x2) <= bx2 + threshold)
            
            is_bottom_edge = (abs(y1 - by2) <= threshold and abs(y2 - by2) <= threshold and 
                             bx1 - threshold <= min(x1, x2) <= max(x1, x2) <= bx2 + threshold)
            
            is_left_edge = (abs(x1 - bx1) <= threshold and abs(x2 - bx1) <= threshold and 
                           by1 - threshold <= min(y1, y2) <= max(y1, y2) <= by2 + threshold)
            
            is_right_edge = (abs(x1 - bx2) <= threshold and abs(x2 - bx2) <= threshold and 
                            by1 - threshold <= min(y1, y2) <= max(y1, y2) <= by2 + threshold)
            
            # 如果是bbox的边，则过滤掉
            if is_top_edge or is_bottom_edge or is_left_edge or is_right_edge or distance <= 10:
                keep_line = False
                print("过滤掉线段：",[x1, y1, x2, y2],"元器件坐标：",[bx1, by1, bx2, by2])
                break
        
        if keep_line:
            filtered_lines_hor.append(line)
    

    for line in vertical_lines:
        x1, y1, x2, y2 = line
        keep_line = True
        
        for anno in anno_list:
            bbox = anno["bbox"]
            bx1, by1, bx2, by2 = bbox
            
            # 扩展的bbox
            bbox_expanded = [
                bx1 - threshold, 
                by1 - threshold, 
                bx2 + threshold, 
                by2 + threshold
            ]
            
            # 检查直线端点是否在bbox边界上
            is_top_edge = (abs(y1 - by1) <= threshold and abs(y2 - by1) <= threshold and 
                          bx1 - threshold <= min(x1, x2) <= max(x1, x2) <= bx2 + threshold)
            
            is_bottom_edge = (abs(y1 - by2) <= threshold and abs(y2 - by2) <= threshold and 
                             bx1 - threshold <= min(x1, x2) <= max(x1, x2) <= bx2 + threshold)
            
            is_left_edge = (abs(x1 - bx1) <= threshold and abs(x2 - bx1) <= threshold and 
                           by1 - threshold <= min(y1, y2) <= max(y1, y2) <= by2 + threshold)
            
            is_right_edge = (abs(x1 - bx2) <= threshold and abs(x2 - bx2) <= threshold and 
                            by1 - threshold <= min(y1, y2) <= max(y1, y2) <= by2 + threshold)
            
            # 如果是bbox的边，则过滤掉
            if is_top_edge or is_bottom_edge or is_left_edge or is_right_edge :
                keep_line = False
                print("过滤掉线段：",[x1, y1, x2, y2],"元器件坐标：",[bx1, by1, bx2, by2])
                break


        for i in ocr_list:
            bx1, by1, bx2, by2 = i
            
            # 扩展的bbox
            bbox_expanded = [
                bx1 - threshold, 
                by1 - threshold, 
                bx2 + threshold, 
                by2 + threshold
            ]
            
            # 检查直线端点是否在bbox边界上
            is_top_edge = (abs(y1 - by1) <= threshold and abs(y2 - by1) <= threshold and 
                          bx1 - threshold <= min(x1, x2) <= max(x1, x2) <= bx2 + threshold)
            
            is_bottom_edge = (abs(y1 - by2) <= threshold and abs(y2 - by2) <= threshold and 
                             bx1 - threshold <= min(x1, x2) <= max(x1, x2) <= bx2 + threshold)
            
            is_left_edge = (abs(x1 - bx1) <= threshold and abs(x2 - bx1) <= threshold and 
                           by1 - threshold <= min(y1, y2) <= max(y1, y2) <= by2 + threshold)
            
            is_right_edge = (abs(x1 - bx2) <= threshold and abs(x2 - bx2) <= threshold and 
                            by1 - threshold <= min(y1, y2) <= max(y1, y2) <= by2 + threshold)
            
            # 如果是bbox的边，则过滤掉
            if is_top_edge or is_bottom_edge or is_left_edge or is_right_edge:
                keep_line = False
                print("过滤掉线段：",[x1, y1, x2, y2],"元器件坐标：",[bx1, by1, bx2, by2])
                break
        
        if keep_line:
            filtered_lines_ver.append(line)

    return filtered_lines_hor,filtered_lines_ver

def filter_inbbox_edges(horizontal_lines,ocr_list):
    """
    简单版本：过滤掉在元器件边界附近的直线
    """
    filtered_lines = []
    
    for line in horizontal_lines:
        x1, y1, x2, y2 = line
        distance = math.sqrt((x2 - x1)**2 + (y2 - y1)**2)
        keep_line = True

        for i in ocr_list:
            bx1, by1, bx2, by2 = i
            
            # 扩展的bbox
            bbox_expanded = [
                bx1, 
                by1, 
                bx2, 
                by2 
            ]
            a = is_line_inside_bbox(x1, y1, x2, y2, bbox_expanded)
            
            # 如果是bbox的边，则过滤掉
            if a : # and distance <= 20
                keep_line = False
                print("过滤掉线段：",[x1, y1, x2, y2],"元器件坐标：",[bx1, by1, bx2, by2])
                break
        
        if keep_line:
            filtered_lines.append(line)

    return filtered_lines


def is_line_inside_bbox(x1, y1, x2, y2, bbox):
    bx1, by1, bx2, by2 = bbox
    return (bx1 <= x1 <= bx2 and bx1 <= x2 <= bx2 and
            by1 <= y1 <= by2 and by1 <= y2 <= by2)