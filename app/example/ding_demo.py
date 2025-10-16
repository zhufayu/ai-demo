# !/usr/bin/env python

import time
import hmac
import hashlib
import base64
import urllib.parse
import requests
from openai import OpenAI
import os
import argparse
import re
from anthropic import Anthropic


system_prompt = """
你是一名资深架构师，请严格审查以下代码提交内容，并从可读性、正确性、性能、安全性和规范设计等角度给出专业建议。  
请根据文件类型（Java/XML 或 Flyway SQL）选择重点审查内容。  
输出时请按“总体评价”和“问题与建议”分类，并对问题按严重性分级（严重 / 一般 / 优化）。

【Java/XML 文件审查重点】：
- 可读性：命名是否规范、结构是否清晰、是否存在重复代码。
- 正确性：逻辑是否正确，异常处理是否完善，边界条件是否考虑周全。
- 性能：算法效率、内存使用、资源释放是否合理。
- 安全：是否存在 SQL 注入、敏感信息硬编码、权限控制缺陷。
- 规范与设计：是否符合编码规范，是否合理应用 SOLID 原则和设计模式。

【Flyway SQL 文件审查重点】：
- 命名规范：文件名应为 V<版本号>__<描述>.sql。
- 幂等性：语句是否可重复执行，避免重复操作。
- 性能：索引设计合理性，字段类型调整的影响。
- 事务性：多个 DML/DDL 是否在事务中执行，保证一致性。
- 提交规范：PR/Commit 描述是否详细列出数据库变更点。

【输出格式】：
### 总体评价
（简述代码整体优点与风险）

### 问题与建议
1. [严重] 问题描述 + 改进建议
2. [一般] 问题描述 + 改进建议
3. [优化] 问题描述 + 改进建议
"""

def check_code(code):
    api_key = "sk-103d4d1db1e24349893d25e0925f85c9"  # 这是你从阿里云百炼获取的 API Key

    client = OpenAI(
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",  # 阿里云百炼 OpenAI 兼容接口
        api_key=api_key
    )
    endpoint_id = "qwen3-coder-plus"
    completion = client.chat.completions.create(
        model=endpoint_id,  # 推理接入点 ID
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": code}
        ],
    )
    return completion.choices[0].message.content

def claude_check_code(code):
    api_key = "69979f26-1747-49e5-8aaa-8ca829d0f9d2"
    client = Anthropic(api_key=api_key)

    response = client.messages.create(
        model="claude-sonnet-4-20250514",  
        max_tokens=1024,
        system=system_prompt,
        messages=[
            {"role": "user", "content": code}
        ]
    )

    # Claude 的返回内容在 response.content 里
    return response.content[0].text



def send_custom_robot_group_message(access_token, secret, msg, at_user_ids=None, at_mobiles=None, is_at_all=False):
    """
    发送钉钉自定义机器人群消息
    :param access_token: 机器人webhook的access_token
    :param secret: 机器人安全设置的加签secret
    :param msg: 消息内容
    :param at_user_ids: @的用户ID列表
    :param at_mobiles: @的手机号列表
    :param is_at_all: 是否@所有人
    :return: 钉钉API响应
    """
    timestamp = str(round(time.time() * 1000))
    string_to_sign = f'{timestamp}\n{secret}'
    hmac_code = hmac.new(secret.encode('utf-8'), string_to_sign.encode('utf-8'), digestmod=hashlib.sha256).digest()
    sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))

    url = f'https://oapi.dingtalk.com/robot/send?access_token={access_token}&timestamp={timestamp}&sign={sign}'

    body = {
        "at": {
            "isAtAll": str(is_at_all).lower(),
            "atUserIds": at_user_ids or [],
            "atMobiles": at_mobiles or []
        },
        "markdown": {
            "title": "代码审查结果",
            "text":  msg
        },
        "msgtype": "markdown"
    }
    headers = {'Content-Type': 'application/json'}
    resp = requests.post(url, json=body, headers=headers)
    print("钉钉自定义机器人群消息响应：%s", resp.text)
    return resp.json()


def send_ding_message(result, userid=None):
    # #  后端群
    # token = "b1ee33ba8f78a8dbd6e4ada19e7346e03169b8d60f41974a37e8a7fd558ef05d"
    # secret = "SECa7318326855688ff30c477d6b0847bef8a6dd39229f629c0d5f9ecc0ca69fe0e"
    
    # 测试群
    token ="485ee35e6952e3f90d63fc6246b9c819d881d9bbef2f0f1a851e1d977cbd4b4d"
    secret ="SECe7d89010bbe290022fb9c958cf4c7fda7ecfb64071145183c17f54736cf63dff"
    config = {
        'access_token': token,
        'secret': secret,
        'userid': '',
        'at_mobiles': userid or '',
        'is_at_all': False,
        'msg': result
    }
    
    # 直接使用配置变量，而不是命令行参数
    # 处理 @用户ID
    at_user_ids = []
    if config['userid']:
        at_user_ids = [u.strip() for u in config['userid'].split(',') if u.strip()]
    # 处理 @手机号
    at_mobiles = []
    if config['at_mobiles']:
        at_mobiles = [m.strip() for m in config['at_mobiles'].split(',') if m.strip()]
    
    send_custom_robot_group_message(
        config['access_token'],
        config['secret'],
        config['msg'],
        at_user_ids=at_user_ids,
        at_mobiles=at_mobiles,
        is_at_all=config['is_at_all']
    )


def read_and_merge_files(directory):
    print("开始处理当前目录下的所有文件...", directory, "...")
    merged_content = ""

    for root, dirs, files in os.walk(directory):
        for filename in files:
            filepath = os.path.join(root, filename)
            if filename.endswith("_result.md"):
                    continue
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read()
                    merged_content += f"\n--- 文件: {filepath} ---\n"
                    merged_content += content
            except Exception as e:
                print(f"无法读取文件: {filepath}, 错误: {e}")

    return merged_content

def save_to_file(content, filename):
    print("保存文件...", filename, "...")
    if not os.path.exists(filename):
        os.makedirs(os.path.dirname(filename), exist_ok=True)
    with open(filename, "w", encoding="utf-8") as f:
        f.write(content)
        
def get_ding_message(result_url,project_name,project_url,commit_id,commit_user,userid):
    titile_msg_with_userid = f"""
审批人：@{userid}  
"""
    titile_msg = f"""
## 🔍 代码审查结果

- 项目名称：[{project_name}]({project_url})  
- 提交ID：{commit_id}  
- 提交人：{commit_user}  
- 审查结果：[详情]({result_url})  
"""
    if userid:
        titile_msg = titile_msg + f"\n- 审批人：@{userid}"
        return titile_msg
    else:
        return titile_msg
 

def main():
    # 创建解析器
    parser = argparse.ArgumentParser(description="代码审查结果")

    # 添加参数
    parser.add_argument("--path", type=str, default=". ", help="代码审查目录")
    parser.add_argument("--project_name", type=str, required=True, help="项目名字")
    parser.add_argument("--project_url", type=str, required=True, help="项目地址")
    parser.add_argument("--commit_id", type=str, default="TTTT ", help="提交ID")
    parser.add_argument("--commit_user", type=str, default="Test", help="提交人")
    parser.add_argument("--userid", type=str, help="钉钉用户ID，用于@指定用户")

    # 解析参数
    args = parser.parse_args()
    
    oss_url = "https://ai-code.hiseas.com/"
    
    #读取java代码
    merged_content = read_and_merge_files(args.path)
    if merged_content != "":
        result = check_code(merged_content)
        result_file_name = args.commit_id + "_result.md"
        save_to_file(result, args.path + "/" + result_file_name)
        result_url = oss_url + result_file_name
        msg = get_ding_message(result_url, args.project_name, args.project_url, args.commit_id, args.commit_user, args.userid)
        userid_to_at = args.userid if args.userid else ''
        send_ding_message(msg, userid_to_at) 
        
    else:
        print("没有代码审查结果")
    
    
if __name__ == '__main__':
    main()
  
    

