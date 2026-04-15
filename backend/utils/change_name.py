import os

def rename_images_in_folder(folder_path):
    """
    将文件夹内所有图片文件名后添加"1"
    """
    # 支持的图片格式
    image_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp','.txt']
    
    # 获取文件夹内所有文件
    try:
        files = os.listdir(folder_path)
    except FileNotFoundError:
        print(f"错误：文件夹 '{folder_path}' 不存在")
        return
    
    renamed_count = 0
    
    for filename in files:
        # 获取文件扩展名
        name, ext = os.path.splitext(filename)
        
        # 检查是否是图片文件
        if ext.lower() in image_extensions:
            # 构建新文件名（在原名字后加1）
            new_name = f"{name}1{ext}"
            old_path = os.path.join(folder_path, filename)
            new_path = os.path.join(folder_path, new_name)
            
            # 重命名文件
            try:
                os.rename(old_path, new_path)
                print(f"重命名: {filename} -> {new_name}")
                renamed_count += 1
            except Exception as e:
                print(f"重命名 {filename} 失败: {e}")
    
    print(f"完成！共重命名了 {renamed_count} 个文件")

# 使用示例
if __name__ == "__main__":
    folder_path = r"temp_data\sss"
    rename_images_in_folder(folder_path)