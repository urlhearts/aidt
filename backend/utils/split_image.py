import cv2
import numpy as np
import os
from math import ceil

def split_image_opencv(image_path, output_dir, patches=16):
    """
    使用OpenCV将图片分割成16个patch
    
    Args:
        image_path: 输入图片路径
        output_dir: 输出目录
        patches: 要分割的patch数量 (默认16)
    """
    # 读取图片
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"无法读取图片: {image_path}")
    
    # 获取图片尺寸
    height, width = img.shape[:2]
    print(f"原图尺寸: {width}x{height}")
    
    # 计算patch的行列数 (4x4网格)
    rows = cols = int(np.sqrt(patches))
    
    # 计算每个patch的尺寸
    patch_height = ceil(height / rows)
    patch_width = ceil(width / cols)
    
    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    base_name = os.path.basename(image_path).split(".")[0]
    # 分割图片
    patch_count = 0
    for i in range(rows):
        for j in range(cols):
            # 计算当前patch的坐标
            y_start = i * patch_height
            y_end = min((i + 1) * patch_height, height)
            x_start = j * patch_width
            x_end = min((j + 1) * patch_width, width)
            
            # 提取patch
            patch = img[y_start:y_end, x_start:x_end]
            
            # 保存patch
            output_path = os.path.join(output_dir, f"{base_name}_patch_{i}_{j}.jpg")
            cv2.imwrite(output_path, patch)
            
            print(f"保存: {output_path} - 尺寸: {patch.shape[1]}x{patch.shape[0]}")
            patch_count += 1
    
    print(f"总共生成了 {patch_count} 个patch")

def main():

    file_name = r"./temp_data/images"
    if os.path.isdir(file_name):
        for i in os.listdir(file_name):
            split_image_opencv(os.path.join(file_name,i), "temp_data/images", patches=16)
    else:
        split_image_opencv(file_name, "temp_data/images", patches=16)
        
if __name__ == "__main__":
    main()