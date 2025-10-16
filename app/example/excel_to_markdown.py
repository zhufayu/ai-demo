import pandas as pd
import os
from typing import Optional, List, Dict, Any


def excel_to_markdown(
    excel_file_path: str,
    sheet_name: Optional[str] = None,
    output_file_path: Optional[str] = None,
    include_index: bool = False,
    table_style: str = "simple",
    max_width: Optional[int] = None
) -> str:
    """
    将Excel文件转换为Markdown格式的表格
    
    Args:
        excel_file_path (str): Excel文件路径
        sheet_name (str, optional): 工作表名称，默认为第一个工作表
        output_file_path (str, optional): 输出Markdown文件路径，如果不指定则只返回字符串
        include_index (bool): 是否包含行索引，默认False
        table_style (str): 表格样式，支持 "simple", "grid", "pipe"，默认"simple"
        max_width (int, optional): 列的最大宽度，超过会截断并添加...
    
    Returns:
        str: Markdown格式的表格字符串
        
    Raises:
        FileNotFoundError: 当Excel文件不存在时
        ValueError: 当参数无效时
    """
    
    # 检查文件是否存在
    if not os.path.exists(excel_file_path):
        raise FileNotFoundError(f"Excel文件不存在: {excel_file_path}")
    
    # 检查文件扩展名
    if not excel_file_path.lower().endswith(('.xlsx', '.xls', '.xlsm')):
        raise ValueError("文件必须是Excel格式 (.xlsx, .xls, .xlsm)")
    
    try:
        # 读取Excel文件
        if sheet_name:
            df = pd.read_excel(excel_file_path, sheet_name=sheet_name)
        else:
            df = pd.read_excel(excel_file_path)
        
        # 如果DataFrame为空，返回空字符串
        if df.empty:
            return ""
        
        # 处理列名，确保是字符串类型
        df.columns = [str(col) for col in df.columns]
        
        # 处理数据，将NaN替换为空字符串
        df = df.fillna('')
        
        # 如果指定了最大宽度，截断过长的内容
        if max_width:
            for col in df.columns:
                df[col] = df[col].astype(str).apply(
                    lambda x: x[:max_width-3] + '...' if len(str(x)) > max_width else str(x)
                )
        
        # 根据样式生成Markdown表格
        if table_style == "simple":
            markdown_table = _generate_simple_table(df, include_index)
        elif table_style == "grid":
            markdown_table = _generate_grid_table(df, include_index)
        elif table_style == "pipe":
            markdown_table = _generate_pipe_table(df, include_index)
        else:
            raise ValueError("table_style必须是 'simple', 'grid', 或 'pipe'")
        
        # 如果指定了输出文件路径，写入文件
        if output_file_path:
            with open(output_file_path, 'w', encoding='utf-8') as f:
                f.write(markdown_table)
            print(f"Markdown文件已保存到: {output_file_path}")
        
        return markdown_table
        
    except Exception as e:
        raise Exception(f"转换Excel文件时出错: {str(e)}")


def _generate_simple_table(df: pd.DataFrame, include_index: bool) -> str:
    """生成简单样式的Markdown表格"""
    lines = []
    
    # 添加表头
    if include_index:
        header = "| Index | " + " | ".join(str(col) for col in df.columns) + " |"
    else:
        header = "| " + " | ".join(str(col) for col in df.columns) + " |"
    lines.append(header)
    
    # 添加分隔线
    if include_index:
        separator = "|------|" + "|".join("------" for _ in df.columns) + "|"
    else:
        separator = "|" + "|".join("------" for _ in df.columns) + "|"
    lines.append(separator)
    
    # 添加数据行
    for idx, row in df.iterrows():
        if include_index:
            row_data = f"| {idx} | " + " | ".join(str(val) for val in row) + " |"
        else:
            row_data = "| " + " | ".join(str(val) for val in row) + " |"
        lines.append(row_data)
    
    return "\n".join(lines)


def _generate_grid_table(df: pd.DataFrame, include_index: bool) -> str:
    """生成网格样式的Markdown表格"""
    lines = []
    
    # 计算每列的最大宽度
    col_widths = []
    if include_index:
        col_widths.append(len("Index"))
    
    for col in df.columns:
        max_width = len(str(col))
        for val in df[col]:
            max_width = max(max_width, len(str(val)))
        col_widths.append(max_width)
    
    # 生成表头
    if include_index:
        header = "+" + "+".join("-" * (width + 2) for width in col_widths) + "+"
        lines.append(header)
        header_row = "| Index" + "".join(f" | {col:<{width}}" for col, width in zip(df.columns, col_widths)) + " |"
        lines.append(header_row)
    else:
        header = "+" + "+".join("-" * (width + 2) for width in col_widths) + "+"
        lines.append(header)
        header_row = "|" + "".join(f" {col:<{width}} |" for col, width in zip(df.columns, col_widths))
        lines.append(header_row)
    
    # 添加分隔线
    lines.append(header)
    
    # 添加数据行
    for idx, row in df.iterrows():
        if include_index:
            row_data = f"| {idx:<{col_widths[0]}}" + "".join(f" | {str(val):<{width}}" for val, width in zip(row, col_widths[1:])) + " |"
        else:
            row_data = "|" + "".join(f" {str(val):<{width}} |" for val, width in zip(row, col_widths))
        lines.append(row_data)
    
    # 添加底部边框
    lines.append(header)
    
    return "\n".join(lines)


def _generate_pipe_table(df: pd.DataFrame, include_index: bool) -> str:
    """生成管道样式的Markdown表格（与simple类似但更清晰）"""
    return _generate_simple_table(df, include_index)


def excel_to_markdown_with_metadata(
    excel_file_path: str,
    sheet_name: Optional[str] = None,
    output_file_path: Optional[str] = None,
    include_sheet_info: bool = True,
    include_file_info: bool = True
) -> str:
    """
    将Excel文件转换为带元数据的Markdown格式
    
    Args:
        excel_file_path (str): Excel文件路径
        sheet_name (str, optional): 工作表名称
        output_file_path (str, optional): 输出文件路径
        include_sheet_info (bool): 是否包含工作表信息
        include_file_info (bool): 是否包含文件信息
    
    Returns:
        str: 带元数据的Markdown内容
    """
    
    # 获取文件信息
    file_info = ""
    if include_file_info:
        file_size = os.path.getsize(excel_file_path) / 1024  # KB
        file_modified = os.path.getmtime(excel_file_path)
        from datetime import datetime
        modified_time = datetime.fromtimestamp(file_modified).strftime('%Y-%m-%d %H:%M:%S')
        
        file_info = f"""# Excel文件转换报告

## 文件信息
- **文件名**: {os.path.basename(excel_file_path)}
- **文件大小**: {file_size:.2f} KB
- **修改时间**: {modified_time}
- **转换时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

"""
    
    # 获取工作表信息
    sheet_info = ""
    if include_sheet_info:
        try:
            excel_file = pd.ExcelFile(excel_file_path)
            sheet_names = excel_file.sheet_names
            sheet_info = f"""## 工作表信息
- **工作表数量**: {len(sheet_names)}
- **工作表列表**: {', '.join(sheet_names)}

"""
        except Exception:
            sheet_info = "## 工作表信息\n- 无法读取工作表信息\n\n"
    
    # 转换表格内容
    if sheet_name:
        table_content = excel_to_markdown(excel_file_path, sheet_name=sheet_name)
        table_section = f"""## 工作表: {sheet_name}

{table_content}

"""
    else:
        # 转换第一个工作表
        table_content = excel_to_markdown(excel_file_path)
        table_section = f"""## 表格内容

{table_content}

"""
    
    # 组合完整内容
    full_content = file_info + sheet_info + table_section
    
    # 如果指定了输出文件路径，写入文件
    if output_file_path:
        with open(output_file_path, 'w', encoding='utf-8') as f:
            f.write(full_content)
        print(f"带元数据的Markdown文件已保存到: {output_file_path}")
    
    return full_content


# 使用示例
if __name__ == "__main__":
    # 示例1: 基本转换
    try:
        # 假设有一个Excel文件
        excel_file_path = "app/国家城市.xlsx"
        result = excel_to_markdown(excel_file_path)
        print(result)
        print("Excel转Markdown转换器已准备就绪！")
        print("使用方法:")
        print("1. excel_to_markdown('file.xlsx') - 基本转换")
        print("2. excel_to_markdown('file.xlsx', table_style='grid') - 网格样式")
        print("3. excel_to_markdown_with_metadata('file.xlsx') - 带元数据转换")
        
    except Exception as e:
        print(f"错误: {e}") 