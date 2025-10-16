import json
import time
import uuid
import asyncio
from typing import TypedDict, Optional, Dict, Any
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

# ---------- 状态定义 ----------
class State(TypedDict):
    step: str
    user_input: Optional[str]
    messages: list
    current_node: str
    node_results: Dict[str, Any]

# ---------- 基础节点类 ----------
class StreamingNode:
    def __init__(self, name: str):
        self.name = name
        self._websocket = None
    
    def set_websocket(self, websocket: WebSocket):
        """设置 WebSocket 连接"""
        self._websocket = websocket
    
    async def send_chunk(self, content: str, node_name: str = None):
        """发送流式数据块"""
        if self._websocket:
            await self._websocket.send_text(
                json.dumps({
                    "type": "chunk",
                    "node": node_name or self.name,
                    "payload": content,
                    "timestamp": time.time()
                })
            )
    
    async def request_input(self, prompt: str = "请输入:"):
        """请求用户输入"""
        if self._websocket:
            await self._websocket.send_text(
                json.dumps({
                    "type": "need_input",
                    "node": self.name,
                    "prompt": prompt
                })
            )
    
    async def wait_for_input(self) -> str:
        """等待用户输入"""
        while True:
            try:
                if self._websocket:
                    data = await self._websocket.receive_text()
                    msg = json.loads(data)
                    if msg.get("type") == "user_input":
                        return msg["value"]
            except Exception as e:
                await asyncio.sleep(0.1)
                continue

# ---------- 具体节点实现 ----------
class DataCollectionNode(StreamingNode):
    def __init__(self):
        super().__init__("data_collection")
    
    async def __call__(self, state: State) -> State:
        if state["user_input"] is None:
            # 请求用户输入
            await self.request_input("请描述您的需求:")
            user_input = await self.wait_for_input()
                    
            await self.send_chunk(f"收到用户输入: {user_input}")
            await asyncio.sleep(0.3)
        else:
            user_input = state["user_input"]
        
        # 流式输出开始信息
        await self.send_chunk("开始数据收集...")
        await asyncio.sleep(0.5)
        
        await self.send_chunk("正在分析用户需求...")
        await asyncio.sleep(0.8)
        
        
        return {
            **state,
            "user_input": user_input,
            "current_node": "data_collection",
            "step": "data_collected"
        }

class AnalysisNode(StreamingNode):
    def __init__(self):
        super().__init__("analysis")
    
    async def __call__(self, state: State) -> State:
        user_input = state["user_input"]
        
        await self.send_chunk("开始分析用户需求...")
        await asyncio.sleep(0.5)
        
        # 模拟分析过程
        analysis_steps = [
            "解析用户输入",
            "识别关键信息",
            "生成分析报告"
        ]
        
        for step in analysis_steps:
            await self.send_chunk(f"分析步骤: {step}")
            await asyncio.sleep(0.6)
        
        # 可以在这里请求更多输入
        await self.request_input("是否需要调整分析方向? (y/n):")
        adjustment = await self.wait_for_input()
        
        await self.send_chunk(f"调整选择: {adjustment}")
        
        return {
            **state,
            "current_node": "analysis",
            "step": "analysis_completed",
            "node_results": {
                **state.get("node_results", {}),
                "analysis": {
                    "user_input": user_input,
                    "adjustment": adjustment
                }
            }
        }

class PlanningNode(StreamingNode):
    def __init__(self):
        super().__init__("planning")
    
    async def __call__(self, state: State) -> State:
        await self.send_chunk("开始制定计划...")
        await asyncio.sleep(0.5)
        
        # 模拟计划制定过程
        planning_steps = [
            "确定目标",
            "制定策略",
            "分配资源",
            "设定时间线"
        ]
        
        for i, step in enumerate(planning_steps, 1):
            await self.send_chunk(f"计划步骤 {i}: {step}")
            await asyncio.sleep(0.7)
        
        # 请求用户确认
        await self.request_input("是否同意这个计划? (y/n):")
        confirmation = await self.wait_for_input()
        
        await self.send_chunk(f"用户确认: {confirmation}")
        
        return {
            **state,
            "current_node": "planning",
            "step": "planning_completed",
            "node_results": {
                **state.get("node_results", {}),
                "planning": {
                    "steps": planning_steps,
                    "confirmation": confirmation
                }
            }
        }

class ExecutionNode(StreamingNode):
    def __init__(self):
        super().__init__("execution")
    
    async def __call__(self, state: State) -> State:
        await self.send_chunk("开始执行计划...")
        await asyncio.sleep(0.5)
        
        # 模拟执行过程
        execution_steps = [
            "初始化执行环境",
            "加载必要资源",
            "执行核心任务",
            "验证执行结果"
        ]
        
        for i, step in enumerate(execution_steps, 1):
            await self.send_chunk(f"执行步骤 {i}: {step}")
            await asyncio.sleep(0.8)
            
            # 在关键步骤请求用户输入
            if i == 2:  # 加载资源后
                await self.request_input("资源加载完成，是否继续? (y/n):")
                continue_choice = await self.wait_for_input()
                await self.send_chunk(f"继续选择: {continue_choice}")
        
        await self.send_chunk("执行完成!")
        
        return {
            **state,
            "current_node": "execution",
            "step": "execution_completed",
            "node_results": {
                **state.get("node_results", {}),
                "execution": {
                    "steps": execution_steps,
                    "status": "completed"
                }
            }
        }

class ReviewNode(StreamingNode):
    def __init__(self):
        super().__init__("review")
    
    async def __call__(self, state: State) -> State:
        await self.send_chunk("开始回顾和总结...")
        await asyncio.sleep(0.5)
        
        # 总结各节点结果
        node_results = state.get("node_results", {})
        
        await self.send_chunk("工作流执行总结:")
        await asyncio.sleep(0.3)
        
        for node_name, result in node_results.items():
            await self.send_chunk(f"- {node_name}: {result}")
            await asyncio.sleep(0.4)
        
        # 最终用户反馈
        await self.request_input("对结果是否满意? (1-5分):")
        satisfaction = await self.wait_for_input()
        
        await self.send_chunk(f"用户满意度: {satisfaction}/5")
        
        return {
            **state,
            "current_node": "review",
            "step": "workflow_completed",
            "node_results": {
                **node_results,
                "review": {
                    "satisfaction": satisfaction,
                    "summary": "工作流执行完成"
                }
            }
        }




# ---------- FastAPI 应用 ----------
app = FastAPI(title="LangGraph Streaming Workflow")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    run_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": run_id}}
    # ---------- 节点实例化 ----------
    data_collection_node = DataCollectionNode()
    analysis_node = AnalysisNode()
    planning_node = PlanningNode()
    execution_node = ExecutionNode()
    review_node = ReviewNode()
    
    
    # 初始化状态
    initial_state = {
        "step": "",
        "user_input": None,
        "messages": [],
        "current_node": "",
        "node_results": {}
    }
    
    # workflow = create_workflow()
    workflow = (
        StateGraph(State)
        .add_node("data_collection", data_collection_node)
        .add_node("analysis", analysis_node)
        .add_node("planning", planning_node)
        .add_node("execution", execution_node)
        .add_node("review", review_node)
        .add_edge(START, "data_collection")
        .add_edge("data_collection", "analysis")
        .add_edge("analysis", "planning")
        .add_edge("planning", "execution")
        .add_edge("execution", "review")
        .add_edge("review", END)
    )
    workflow = workflow.compile(checkpointer=MemorySaver())
    # 为所有节点设置 WebSocket 连接
    for node in [data_collection_node, analysis_node, planning_node, execution_node, review_node]:
        node.set_websocket(websocket)
    
    try:
        # 发送开始消息
        await websocket.send_text(
            json.dumps({
                "type": "workflow_start",
                "run_id": run_id,
                "message": "工作流开始执行"
            })
        )
        
        # 执行工作流
        async for event in workflow.astream(
            initial_state,
            config=config,
            stream_mode="updates"
        ):
            # 可以在这里处理工作流事件
            pass
        
        # 发送完成消息
        await websocket.send_text(
            json.dumps({
                "type": "workflow_completed",
                "run_id": run_id,
                "message": "工作流执行完成"
            })
        )
        
    except WebSocketDisconnect:
        print(f"WebSocket disconnected for run_id: {run_id}")
    except Exception as e:
        print(f"工作流执行出错: {str(e)}")
        await websocket.send_text(
            json.dumps({
                "type": "error",
                "message": f"工作流执行出错: {str(e)}"
            })
        )
    finally:
        await websocket.close()

@app.get("/")
async def root():
    return {"message": "LangGraph Streaming Workflow API"}

@app.get("/health")
async def health():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9090, log_level="info")