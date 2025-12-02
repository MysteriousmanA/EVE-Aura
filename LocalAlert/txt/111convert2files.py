import os
import glob

def convert_py_to_txt():
    """
    将当前目录下的所有.py文件重命名为.txt文件
    """
    # 获取当前目录下所有的.py文件
    py_files = glob.glob("*.py")
    
    # 排除当前运行的脚本文件（可选）
    current_script = os.path.basename(__file__)
    
    converted_files = []
    
    for py_file in py_files:
        # 跳过当前脚本文件，避免自修改
        if py_file == current_script:
            continue
            
        # 生成新的txt文件名
        base_name = os.path.splitext(py_file)[0]
        txt_file = base_name + ".txt"
        
        # 重命名文件
        try:
            os.rename(py_file, txt_file)
            print(f"已将 {py_file} 重命名为 {txt_file}")
            converted_files.append((py_file, txt_file))
        except OSError as e:
            print(f"重命名 {py_file} 时出错: {e}")
    
    if not converted_files:
        print("当前目录下没有找到.py文件需要转换")
    else:
        print(f"\n总共转换了 {len(converted_files)} 个文件")

def convert_txt_to_py():
    """
    将当前目录下的所有.txt文件重命名为.py文件（可选的逆向操作）
    """
    txt_files = glob.glob("*.txt")
    
    converted_files = []
    
    for txt_file in txt_files:
        # 检查是否原本是py文件转换过来的（可选检查）
        base_name = os.path.splitext(txt_file)[0]
        py_file = base_name + ".py"
        
        try:
            os.rename(txt_file, py_file)
            print(f"已将 {txt_file} 重命名为 {py_file}")
            converted_files.append((txt_file, py_file))
        except OSError as e:
            print(f"重命名 {txt_file} 时出错: {e}")
    
    if not converted_files:
        print("当前目录下没有找到.txt文件需要转换回.py")
    else:
        print(f"\n总共转换了 {len(converted_files)} 个文件")

if __name__ == "__main__":
    print("Python文件转换工具")
    print("1. 将.py文件转换为.txt文件")
    print("2. 将.txt文件转换回.py文件")
    
    choice = input("请选择操作 (1 或 2): ").strip()
    
    if choice == "1":
        convert_py_to_txt()
    elif choice == "2":
        convert_txt_to_py()
    else:
        print("无效选择，执行默认操作：转换.py为.txt")
        convert_py_to_txt()
