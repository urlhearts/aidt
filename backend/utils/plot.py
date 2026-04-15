import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import os
from pathlib import Path
import cv2

def draw_detection_with_lines(image, det_results, final_list, output_path, ocr_data=None):
# 绘制检测框
    for i, object_prediction in enumerate(det_results.object_prediction_list):
        bbox_x1, bbox_y1, bbox_x2, bbox_y2 = object_prediction.bbox.minx, object_prediction.bbox.miny, object_prediction.bbox.maxx, object_prediction.bbox.maxy
        category_name = object_prediction.category.name
        score = object_prediction.score.value
        
        # 绘制检测框
        cv2.rectangle(image, (int(bbox_x1), int(bbox_y1)), (int(bbox_x2), int(bbox_y2)), (255, 0, 0), 2)
        
        # 标注检测框信息
        label = f"{category_name}_{i}: {score:.2f}"
        cv2.putText(image, label, (int(bbox_x1), int(bbox_y1)-10), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
    
    # 绘制OCR检测框
    if ocr_data:
        for item in ocr_data:
            if len(item) == 3:
                box, text, rotation = item
            else:
                box, text = item
            
            # box is [[x1,y1], [x2,y1], [x2,y2], [x1,y2]]
            pts = np.array(box, np.int32)
            pts = pts.reshape((-1, 1, 2))
            # 使用绿色绘制OCR框
            cv2.polylines(image, [pts], True, (0, 255, 0), 2)
            
            # 可选：显示识别文字
            # x, y = box[0]
            # cv2.putText(image, text, (int(x), int(y)-5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

    # 绘制最终线段
    for i, line in enumerate(final_list):
        x1, y1, x2, y2 = map(int, line)
        cv2.line(image, (x1, y1), (x2, y2), (0, 0, 255), 1)
        # cv2.putText(result_img, f'H{i}', (x1, y1-20), 
        #            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    
    # for i, line in enumerate(final_list):
    #     x1, y1, x2, y2 = map(int, line)
    #     cv2.line(image, (x1, y1), (x2, y2), (0, 255, 0), 1)
    #     # cv2.putText(result_img, f'V{i}', (x1-60, y1), 2
    #     #            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
   
    # 保存综合结果
    cv2.imwrite(output_path, image)

def visualize_topo_list_individual(topo_list, final_list=None, output_dir="result", figsize=(10, 8)):
    """
    为每个实体单独生成清晰的关系图
    """
    # 创建输出目录
    os.makedirs(output_dir,exist_ok=True)
    for i, topo in enumerate(topo_list):
        fig, ax = plt.subplots(1, 1, figsize=figsize)
        
        # 设置左上角为原点
        ax.invert_yaxis()
        
        # 获取当前实体信息
        entity = topo["entity"]
        bbox = entity["bbox"]
        category = entity.get("catgory", "unknown")
        
        # 1. 首先绘制背景线段（浅灰色，细线）
        if final_list is not None:
            for line in final_list:
                ax.plot([line[0], line[2]], [line[1], line[3]], 
                       color='lightgray', linewidth=0.5, alpha=0.4, zorder=1)
        
        # 2. 绘制当前实体（蓝色，突出显示）
        current_color = 'blue'
        rect = patches.Rectangle(
            (bbox[0], bbox[1]), bbox[2]-bbox[0], bbox[3]-bbox[1],
            linewidth=3, edgecolor=current_color, facecolor=current_color, 
            alpha=0.2, zorder=10, label=f'Current: {category}_{i}'
        )
        ax.add_patch(rect)
        
        # 3. 只绘制与当前实体有关系的其他实体
        related_entities = set()
        relations = topo.get("relation", [])
        
        # 从关系路径中收集相关实体
        for relation_path in relations:
            for segment in relation_path:
                if "bbox" in segment:
                    related_entities.add(tuple(segment["bbox"]))
        
        # 绘制相关实体（橙色）
        for j, other_topo in enumerate(topo_list):
            if i == j:
                continue
                
            other_entity = other_topo["entity"]
            other_bbox = other_entity["bbox"]
            other_category = other_entity.get("catgory", "unknown")
            
            # 只绘制相关的实体
            if tuple(other_bbox) in related_entities:
                other_rect = patches.Rectangle(
                    (other_bbox[0], other_bbox[1]), other_bbox[2]-other_bbox[0], other_bbox[3]-other_bbox[1],
                    linewidth=2, edgecolor='red', facecolor='red', alpha=0.3,
                    zorder=9, label=f'Related: {other_category}_{j}'
                )
                ax.add_patch(other_rect)
        
        # 4. 绘制关系路径（使用不同颜色区分不同路径）
        path_colors = ['green', 'purple', 'orange', 'brown', 'pink']
        for path_idx, relation_path in enumerate(relations):
            color = path_colors[path_idx % len(path_colors)]
            draw_clean_relation_path(ax, relation_path, color, path_idx)
        
        # 5. 设置坐标轴和显示范围
        setup_clean_axes(ax, topo, relations)
        
        # 6. 添加图例
        ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=8)
        
        # 保存图像
        filename = os.path.join(output_dir, f'topology_{category}_{i}.png')
        plt.savefig(filename, dpi=300, bbox_inches='tight')
        plt.close()
        
        print(f"Saved: {filename}")

def draw_clean_relation_path(ax, relation_path, color, path_idx):
    """绘制清晰的关系路径"""
    path_points = []
    
    for segment in relation_path:
        if "line" in segment:
            line = segment["line"]
            # 绘制主要路径线
            ax.plot([line[0], line[2]], [line[1], line[3]], 
                   color=color, linewidth=2.5, alpha=0.8, 
                   label=f'Path {path_idx+1}', zorder=5)
            
            # 标记路径端点
            ax.scatter([line[0], line[2]], [line[1], line[3]], 
                      color=color, s=30, zorder=6, alpha=0.8)
            
            path_points.extend([(line[0], line[1]), (line[2], line[3])])
            
        elif "bbox" in segment:
            # 目标bbox已经在主函数中绘制，这里只添加特殊标记
            bbox = segment["bbox"]
            center_x = (bbox[0] + bbox[2]) / 2
            center_y = (bbox[1] + bbox[3]) / 2
            
            # 在目标中心添加星形标记
            ax.scatter(center_x, center_y, color=color, s=100, 
                      marker='*', zorder=15, alpha=0.9)
            
        elif "tripipe" in segment:
            # 丁字路口标记
            tripipe = segment["tripipe"]
            point1, line2 = tripipe[0], tripipe[1]
            
            ax.scatter(point1[0], point1[1], color='orange', s=60, 
                      marker='s', zorder=7, alpha=0.9)
    
    # 绘制路径方向箭头（只在路径较长时）
    if len(path_points) > 1:
        for j in range(len(path_points)-1):
            start, end = path_points[j], path_points[j+1]
            dx = end[0] - start[0]
            dy = end[1] - start[1]
            distance = np.sqrt(dx**2 + dy**2)
            
            if distance > 30:  # 只在足够长的线段上绘制箭头
                ax.arrow(start[0], start[1], dx*0.8, dy*0.8,
                        head_width=8, head_length=10, fc=color, ec=color, 
                        alpha=0.7, zorder=6)

def setup_clean_axes(ax, topo, relations):
    """设置清晰的坐标轴和显示范围"""
    entity = topo["entity"]
    bbox = entity["bbox"]
    
    # 收集所有需要显示的点
    all_x = [bbox[0], bbox[2]]
    all_y = [bbox[1], bbox[3]]
    
    for relation_path in relations:
        for segment in relation_path:
            if "line" in segment:
                line = segment["line"]
                all_x.extend([line[0], line[2]])
                all_y.extend([line[1], line[3]])
            elif "bbox" in segment:
                bbox_seg = segment["bbox"]
                all_x.extend([bbox_seg[0], bbox_seg[2]])
                all_y.extend([bbox_seg[1], bbox_seg[3]])
    
    # 计算合适的显示范围
    if all_x and all_y:
        x_min, x_max = min(all_x), max(all_x)
        y_min, y_max = min(all_y), max(all_y)
        
        width = x_max - x_min
        height = y_max - y_min
        
        margin_x = max(50, width * 0.15)
        margin_y = max(50, height * 0.15)
        
        ax.set_xlim(x_min - margin_x, x_max + margin_x)
        ax.set_ylim(y_max + margin_y, y_min - margin_y)  # 注意Y轴反转
    
    ax.set_xlabel('X Coordinate')
    ax.set_ylabel('Y Coordinate (Top to Bottom)')
    ax.set_title(f'Topology Visualization - Entity {topo["entity"].get("catgory", "unknown")}')
    ax.grid(True, alpha=0.2, zorder=1)
    ax.set_aspect('equal')  # 保持比例一致

def generate_clean_summary(topo_list, final_list=None, output_dir="result", figsize=(12, 10)):
    """生成清晰的汇总图"""
    fig, ax = plt.subplots(1, 1, figsize=figsize)
    ax.invert_yaxis()
    
    # 颜色配置
    entity_colors = plt.cm.tab10(np.linspace(0, 1, len(topo_list)))
    
    # 绘制背景线段
    if final_list is not None:
        for line in final_list:
            ax.plot([line[0], line[2]], [line[1], line[3]], 
                   'gray', linewidth=2, alpha=0.9, zorder=1)
    
    all_x, all_y = [], []
    
    # 绘制所有实体
    for i, topo in enumerate(topo_list):
        color = entity_colors[i]
        entity = topo["entity"]
        bbox = entity["bbox"]
        category = entity.get("catgory", "unknown")
        
        all_x.extend([bbox[0], bbox[2]])
        all_y.extend([bbox[1], bbox[3]])
        
        # 绘制实体
        rect = patches.Rectangle(
            (bbox[0], bbox[1]), bbox[2]-bbox[0], bbox[3]-bbox[1],
            linewidth=2, edgecolor=color, facecolor=color, alpha=0.4,
            label=f'{category}_{i}', zorder=5
        )
        ax.add_patch(rect)
        
        # 在实体中心添加标签
        center_x = (bbox[0] + bbox[2]) / 2
        center_y = (bbox[1] + bbox[3]) / 2
        ax.text(center_x, center_y, f'{i}', ha='center', va='center', 
                fontsize=8, fontweight='bold', color='darkred', zorder=10)
    
    # 设置显示范围
    if all_x and all_y:
        margin = max(50, (max(all_x)-min(all_x))*0.1, (max(all_y)-min(all_y))*0.1)
        ax.set_xlim(min(all_x)-margin, max(all_x)+margin)
        ax.set_ylim(max(all_y)+margin, min(all_y)-margin)
    
    ax.set_xlabel('X Coordinate')
    ax.set_ylabel('Y Coordinate (Top to Bottom)')
    ax.set_title('Topology Overview - All Entities')
    ax.grid(True, alpha=0.2)
    ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
    ax.set_aspect('equal')
    
    plt.tight_layout()
    summary_path = os.path.join(output_dir, 'topology_overview.png')
    plt.savefig(summary_path, dpi=300, bbox_inches='tight')
    plt.close()
    
    print(f"Saved overview: {summary_path}")

def create_white_canvas(width=800, height=600):
    """创建白色画布"""
    return np.ones((height, width, 3), dtype=np.uint8) * 255

def draw_detection_ocr_lines(image, det_results, ocr_results, final_list, output_path):
    """
    绘制目标检测框、OCR识别结果和线段的综合图像
    """
    # 创建原图副本
    result_img = create_white_canvas(image.shape[1],image.shape[0])
    # 绘制检测框
    for i, object_prediction in enumerate(det_results.object_prediction_list):
        bbox_x1, bbox_y1, bbox_x2, bbox_y2 = object_prediction.bbox.minx, object_prediction.bbox.miny, object_prediction.bbox.maxx, object_prediction.bbox.maxy
        category_name = object_prediction.category.name
        score = object_prediction.score.value
        
        # 绘制检测框 - 蓝色
        cv2.rectangle(result_img, (int(bbox_x1), int(bbox_y1)), (int(bbox_x2), int(bbox_y2)), (255, 0, 0), 2)
        
        # 标注检测框信息
        label = f"{category_name}_{i}: {score:.2f}"
        cv2.putText(result_img, label, (int(bbox_x1), int(bbox_y1)-10), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
    
    # 绘制OCR识别结果 - 绿色
    for i, det in enumerate(ocr_results[0]["rec_polys"]):
        # 将坐标转换为整数
        x1, y1, x2, y2 = det[0][0],det[0][1],det[1][0],det[2][1]
        # 绘制文本框多边形
        cv2.rectangle(result_img,(x1, y1),(x2, y2),(157,157,157),2)
    
    # 绘制最终线段 - 红色
    for i, line in enumerate(final_list):
        x1, y1, x2, y2 = map(int, line)
        cv2.line(result_img, (x1, y1), (x2, y2), (0, 0, 255), 3)
        
        # 可选：在线段中点标注线段编号
        mid_x = (x1 + x2) // 2
        mid_y = (y1 + y2) // 2
        cv2.putText(result_img, f'L{i}', (mid_x, mid_y), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
    
    # 保存结果图像
    cv2.imwrite(output_path, result_img)
    print(f"综合结果图已保存至: {output_path}")
    
    return result_img

# 使用示例
if __name__ == "__main__":
    # 示例数据格式
    sample_topo_list = [
        {
            "entity": {"bbox": [100, 100, 200, 150], "catgory": "room"},
            "relation": [
                [
                    {"line": [150, 150, 300, 200]},
                    {"bbox": [250, 180, 350, 230], "catgory": "door"}
                ]
            ]
        }
    ]
    
    # 生成图像
    visualize_topo_list_individual(sample_topo_list, None, "result")
    generate_clean_summary(sample_topo_list, None, "result")
    print("Clean visualization completed!")