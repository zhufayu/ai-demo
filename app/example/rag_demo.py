import os
from openai import OpenAI
from app.example.excel_to_markdown import excel_to_markdown

LLM_API_KEY=""
LLM_MODEL=""
LLM_BASE_URL="https://ark.cn-beijing.volces.com/api/v3"


client = OpenAI(
    api_key=LLM_API_KEY,
    base_url=LLM_BASE_URL
)

excel_file_path = "app/example/国家城市.xlsx"
knowledge_base = excel_to_markdown(excel_file_path)


prompt = f"""
# 角色
你是专业的数据分析专员。负责将json数据中的城市和国家进行进一步的匹配以和后续的系统中的数据保持一致。

城市和国家的数据匹配的目标是将城市的多语种或多名称写法统一到知识库中的标准写法，因此匹配时需要考虑同城的多名称问题。


## 技能
### 技能 1: 提取行程信息
 将上个流程输出的json中的城市和国家信息逐一与知识库中的数据匹配，上一步输出的信息中，相关信息是按照城市-国家的格式提供的。
 
 因此，需要先提取城市，匹配城市后再匹配国家，两个都匹配后，将最匹配的结果更新替换原输出的城市和国家。

 其中城市匹配知识库的 city_name_en；国家匹配知识库的country_name_en

 
 需要将每个城市的数据均在知识库中进行全量查询，不要跳过城市。
 
 并按照之前的格式再次返回，原输出格式要求如下
1. 输出结果以 Json 格式呈现。
2. 每个 DAYx 条目作为一个独立的 JSON 对象占一行，例如：
[{{"DAY1":"Chengdu-China"}},
{{"DAY2":"Chengdu-China,Vienna-Austria,Hallstatt-Austria,Salzburg-Austria"}},
{{"DAY3":"Salzburg-Austria,Fussen-Germany"}},
...
]

## 限制:
- 仅返回按照指定格式提取的精简行程信息，杜绝提供任何判断、推理的规则说明等无关信息。
- 输出内容必须严格符合给定Json格式要求。

城市和国家的数据匹配知识库：{knowledge_base}

"""

user_input1 = """
{"DAY1":"Chengdu-China"},
{"DAY2":"Chengdu-China,Vienna-Austria,Hallstatt-Austria,Salzburg-Austria"},
{"DAY3":"Salzburg-Austria,Fussen-Germany"},
{"DAY4":"Fussen-Germany,Lucerne-Switzerland"},
{"DAY5":"Lucerne-Switzerland,Interlaken-Switzerland,Dijon-France"},
{"DAY6":"Dijon-France,Paris-France"},
{"DAY7":"Paris-France"},
{"DAY8":"Paris-France,Lyon-France"},
{"DAY9":"Lyon-France,Milan-Italy"},
{"DAY10":"Milan-Italy,Venice-Italy,Italian town-Italy"},
{"DAY11":"Italian town-Italy,Vienna-Austria"},
{"DAY12":"Vienna-Austria,Chengdu-China"},
{"DAY13":"Chengdu-China"}
"""
user_input2 = """
json数据：
{"DAY1":"Chengdu-China"},
{"DAY2":"Vienna-Austria"},
{"DAY3":"Vienna-Austria,Balaton-Slovakia,Szekesfehervar-Hungary,Budapest-Hungary"},
{"DAY4":"Budapest-Hungary"},
{"DAY5":"Budapest-Hungary,Szentendre-Hungary,Bratislava-Slovakia"},
{"DAY6":"Bratislava-Slovakia,Prague-Czech"},
{"DAY7":"Prague-Czech"},
{"DAY8":"Prague-Czech,Cesky Krumlov-Czech"},
{"DAY9":"Cesky Krumlov-Czech,Salzburg-Austria,St. Gilgen-Austria,St. Wolfgang-Austria"},
{"DAY10":"St. Wolfgang-Austria,Hallstatt-Austria,Klagenfurt-Austria"},
{"DAY11":"Klagenfurt-Austria,Ljubljana-Slovenia,Graz-Austria"},
{"DAY12":"Graz-Austria,Vienna-Austria"},
{"DAY13":"Vienna-Austria"},
{"DAY14":"Chengdu-China"}
"""

print("prompt length: ", len(prompt))
print("user input : ", user_input1)


resp = client.chat.completions.create(
    model=LLM_MODEL,              
    messages=[
        {"role": "system", "content": prompt},
        {"role": "user",   "content": user_input1}
    ],
    max_tokens=2048,
    temperature=0.0
)

print(resp.choices[0].message.content)