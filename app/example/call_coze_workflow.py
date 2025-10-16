# 4. 调用Coze API的函数
import requests
import json
import logging
from app.example.postgresql_db import PostgreSQLDB
import threading
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def call_coze_workflow(workflow_id, input_text, api_key):
    """
    调用Coze工作流API
    
    Args:
        workflow_id (str): 工作流ID
        input_text (str): 输入文本
        api_key (str): API密钥
    
    Returns:
        dict: API响应结果
    """
    url = "https://api.coze.cn/v1/workflow/stream_run"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    data = {
        "workflow_id": workflow_id,
        "parameters": {
            "input": input_text
        }
    }
    
    try:
        print(f"发送请求到: {url}")
        print(f"请求头: {headers}")
        print(f"请求数据: {json.dumps(data, indent=2, ensure_ascii=False)}")
        
        response = requests.post(url, headers=headers, json=data)
        
        print(f"响应状态码: {response.status_code}")
        # print(f"响应头: {dict(response.headers)}")
        
        # 检查响应状态码
        if response.status_code != 200:
            print(f"HTTP错误: {response.status_code}")
            return None
            
        # 检查响应内容是否为空
        if not response.text.strip():
            print("响应内容为空")
            return None
            
        # 处理Server-Sent Events (SSE)格式
        # print("检测到SSE流式响应，正在解析...")
        events = parse_sse_response(response.text)
        
        # 提取最终输出
        final_output = extract_final_output(events)
        return final_output
            
    except requests.exceptions.RequestException as e:
        print(f"请求异常: {e}")
        return None

def parse_sse_response(sse_text):
    """
    解析SSE响应文本
    """
    events = []
    lines = sse_text.strip().split('\n')
    
    current_event = {}
    for line in lines:
        line = line.strip()
        if not line:
            if current_event:
                events.append(current_event)
                current_event = {}
            continue
            
        if line.startswith('id:'):
            current_event['id'] = line[3:].strip()
        elif line.startswith('event:'):
            current_event['event'] = line[6:].strip()
        elif line.startswith('data:'):
            current_event['data'] = line[5:].strip()
    
    # 添加最后一个事件
    if current_event:
        events.append(current_event)
    
    return events

def extract_final_output(events):
    """
    从SSE事件中提取最终输出
    """
    result = {
        'events': events,
        'final_output': None,
        'debug_url': None,
        'usage': None,
        'node_info': None
    }
    
    for event in events:
        if event.get('event') == 'Message' and event.get('data'):
            try:
                data = json.loads(event['data'])
                if 'content' in data:
                    # 解析content字段中的JSON字符串
                    content = json.loads(data['content'])
                    if 'output' in content:
                        result['final_output'] = content['output']
                    
                    # 提取其他有用信息
                    if 'node_title' in data:
                        result['node_info'] = {
                            'node_title': data['node_title'],
                            'node_type': data.get('node_type'),
                            'node_id': data.get('node_id')
                        }
                    
                    if 'usage' in data:
                        result['usage'] = data['usage']
                        
            except json.JSONDecodeError:
                continue
        elif event.get('event') == 'Done' and event.get('data'):
            try:
                data = json.loads(event['data'])
                if 'debug_url' in data:
                    result['debug_url'] = data['debug_url']
            except json.JSONDecodeError:
                continue
    
    return result

def process_page(page_num, page_size, db_config, api_key, workflow_id,filters):
    """
    处理单个页面的数据
    
    Args:
        page_num: 页码
        page_size: 页面大小
        db_config: 数据库配置
        api_key: API密钥
        workflow_id: 工作流ID
    """
    # 为每个线程创建独立的数据库连接
    db = PostgreSQLDB(**db_config)
    
    try:
        # filters = {"status": "1","alternate_names":"null","type":"2"}
        result = db.get_locations_paginated(page=page_num, page_size=page_size, filters=filters)
        
        input_name_list = []
        input_id_list = []
        compare_list = []
        alternate_names_list = []
        INPUT_TEXT = "["
        
        for item in result['data']:
            INPUT_TEXT += f"""'{item['name_en']}',"""
            input_name_list.append(item['name_en'])
            input_id_list.append(item['id'])
            compare_list.append(str(item['id']) + " " + item['name_en'])
            alternate_names_list.append(item['alternate_names'])
            
        INPUT_TEXT = INPUT_TEXT.rstrip(',') + "]"
        print(f"线程 {threading.current_thread().name} - 处理第 {page_num} 页: {input_name_list}")
        
        coze_result = call_coze_workflow(workflow_id, INPUT_TEXT, api_key)   
    
        if coze_result and coze_result.get('final_output'):
            print(f"线程 {threading.current_thread().name} - coze结果： {coze_result['final_output']}")
            print(f"线程 {threading.current_thread().name} - 数据库里结果： {alternate_names_list}")
            
            coze_result_list = json.loads(coze_result['final_output'])
            update_items = []
            
            for i in range(len(coze_result_list)):
                alternate_name = alternate_names_list[i]
                english_name = coze_result_list[i]
                if not english_name:
                    continue

                # Normalize and check presence in comma-separated alternate_name
                alt = (alternate_name or "").strip().strip(',')
                exists = False
                if alt:
                    # Match exact token with comma boundaries to avoid partial matches
                    pattern = rf'(^|\s*,\s*){re.escape(english_name)}(\s*,\s*|$)'
                    exists = re.search(pattern, alt) is not None

                if not exists:
                    alt = f"{alt},{english_name}" if alt else english_name
                    data = {}
                    data["id"] = input_id_list[i]
                    data["name_en"] = input_name_list[i]
                    data["alternate_names"] = alt
                    print(f"线程 {threading.current_thread().name} - 更新: {data}")
                    update_items.append(data)
                else:
                    print(f"线程 {threading.current_thread().name} - 已存在: {english_name}")
            
            if update_items:
                db.update_location_alternate_names(update_items)
                print(f"线程 {threading.current_thread().name} - 批量更新完成，共 {len(update_items)} 条")
        else:
            print(f"线程 {threading.current_thread().name} - 第 {page_num} 页处理失败或无结果")
            
    except Exception as e:
        print(f"线程 {threading.current_thread().name} - 第 {page_num} 页处理失败: {e}")
    finally:
        db.close()

def print_formatted_result(result):
    """
    格式化打印结果
    """
    print("\n" + "="*50)
    print("🎯 Coze工作流执行结果")
    print("="*50)
    
    if result['final_output']:
        print(f"📤 最终输出: {result['final_output']}")
    
    if result['usage']:
        print(f"\n📊 使用统计:")
        print(f"   输入字符数: {result['usage'].get('input_count', 'N/A')}")
        print(f"   输出字符数: {result['usage'].get('output_count', 'N/A')}")
        print(f"   总Token数: {result['usage'].get('token_count', 'N/A')}")
    
    if result['node_info']:
        print(f"\n🔧 节点信息:")
        print(f"   节点标题: {result['node_info']['node_title']}")
        print(f"   节点类型: {result['node_info']['node_type']}")
        print(f"   节点ID: {result['node_info']['node_id']}")
    
    if result['debug_url']:
        print(f"\n🔗 调试链接: {result['debug_url']}")
    
    print("="*50)

# 使用示例
def main():
    """使用示例 - 多线程版本"""
    # 数据库配置
    db_config = {
        "host": "",
        "port": 5432,
        "database": "common",
        "user": "postgres",
        "password": ""
    }
    API_KEY = ""
    WORKFLOW_ID = "7538724332152864811"
    
    # 创建数据库实例用于获取总数
    db = PostgreSQLDB(**db_config)
    
    # 类型  1.国家,2.城市    
    # 状态  1.启用 2.未启用
    # filters = {"status": "1","type":"2","alternate_names":"null"}
    filters = {"status": "1","type":"2"}
    
    try:
        page_size = 5
        total_count = db.get_location_count(filters=filters)
        print(f"总数: {total_count}")
        total_pages = (total_count + page_size - 1) // page_size
        print(f"总页数: {total_pages}")
        
        # 使用线程池处理页面
        max_workers = 6  # 限制并发线程数，避免API限制
        print(f"使用 {max_workers} 个线程并发处理")
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # 提交所有页面任务
            future_to_page = {
                executor.submit(process_page, page_num, page_size, db_config, API_KEY, WORKFLOW_ID,filters): page_num 
                for page_num in range(1, total_pages + 1)
            }
            
            # 等待所有任务完成
            completed_pages = 0
            for future in as_completed(future_to_page):
                page_num = future_to_page[future]
                try:
                    future.result()  # 获取结果，如果有异常会在这里抛出
                    completed_pages += 1
                    print(f"✅ 第 {page_num} 页处理完成 ({completed_pages}/{total_pages})")
                except Exception as e:
                    print(f"❌ 第 {page_num} 页处理失败: {e}")
        
        print(f"🎉 所有页面处理完成！共处理 {completed_pages}/{total_pages} 页")
        
    except Exception as e:
        print(f"操作失败: {e}")
    finally:
        db.close()
        
# 使用示例
if __name__ == "__main__":
    main()