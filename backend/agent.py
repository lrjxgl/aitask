from typing import Dict, List, Any, Optional
from llm_client import LLMClient
from tool_manager import ToolManager
from agent_app import AppCreator
from agent_tool import AgentTool
from agent_skills import agent_skills
from agent_cmd import AgentCmd
from config import get_settings
import json
import asyncio
from datetime import datetime
import logging
import os
import psutil
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def get_file_url(file_path: str) -> str:
    if not file_path:
        return ""
    if file_path.startswith('http'):
        return file_path
    
    settings = get_settings()
    base_url = settings.SERVER_URL
    
    base_dir = Path(__file__).parent
    abs_path = os.path.abspath(file_path).replace('\\', '/')
    
    try:
        rel_path = Path(abs_path).relative_to(base_dir)
        return f"{base_url}/api/file?path={rel_path}"
    except ValueError:
        pass
    
    ai_tools_dir = base_dir / "ai_tools"
    try:
        rel_path = Path(abs_path).relative_to(ai_tools_dir)
        return f"{base_url}/api/file?path={rel_path}"
    except ValueError:
        pass
    
    outputs_dir = base_dir / "outputs"
    try:
        rel_path = Path(abs_path).relative_to(outputs_dir)
        return f"{base_url}/api/file?path={rel_path}"
    except ValueError:
        pass
    
    return f"{base_url}/api/file?path={abs_path}"


class Agent:
    def __init__(self):
        self.llm_client = LLMClient()
        self.tool_manager = ToolManager()
        self.agent_tool = AgentTool(self.tool_manager, self.llm_client)
        self.agent_skills = agent_skills
        self.agent_cmd = AgentCmd(self.tool_manager, self.llm_client)
        self.app_creator = AppCreator()
        self.conversation_history: List[Dict[str, Any]] = []
        self.current_task: Optional[Dict[str, Any]] = None
        self.task_status: str = "idle"
        self.max_iterations: int = 10
        self.pid_file = Path(__file__).parent / "ai_tools" / ".code_generation.pid"
    
    async def initialize(self):
        await self.tool_manager.initialize()
        await self.agent_cmd.initialize()
        self._ensure_single_process()
    
    def _ensure_single_process(self):
        current_pid = os.getpid()
        
        if self.pid_file.exists():
            try:
                with open(self.pid_file, 'r') as f:
                    old_pid = int(f.read().strip())
            except:
                old_pid = None
            
            if old_pid and old_pid != current_pid:
                if psutil.pid_exists(old_pid):
                    logger.warning(f"检测到已有进程运行: {old_pid}")
                    return
        
        try:
            self.pid_file.write_text(str(current_pid))
        except Exception as e:
            logger.warning(f"无法写入PID文件: {e}")
    
    async def process_task(
        self,
        task: str,
        files: List[Dict[str, Any]] = None,
        session_id: str = None,
        on_progress: callable = None
    ) -> Dict[str, Any]:
        if session_id:
            from session_db import session_db
            session_data = session_db.get_session(session_id)
            if session_data and session_data.get("messages"):
                self.conversation_history = session_data["messages"][-10:]
            else:
                self.conversation_history = []
        else:
            self.conversation_history = []
        
        file_info = ""
        if files:
            file_info = f"\n\n附件文件：\n" + "\n".join([
                f"- {f.get('name', 'unknown')} ({f.get('path', '')})"
                for f in files
            ])
        
        self.conversation_history.append({
            "role": "user",
            "content": task,
            "files": files
        })
        
        if on_progress:
            await on_progress({
                "status": "classifying",
                "message": "正在分析输入类型..."
            })
        
        system_info = self.tool_manager.get_system_info()
        ai_commands = self.agent_cmd.get_ai_commands()
        available_skills = self.agent_skills.get_all_skills()
        
        classification = await self.llm_client.classify_input(
            task + file_info, 
            system_info, 
            ai_commands, 
            self.conversation_history,
            available_skills
        )
        
        logger.info("=" * 60)
        logger.info(f"[任务分析] 用户输入: {task}")
        if files:
            logger.info(f"[任务分析] 附件文件: {json.dumps(files, ensure_ascii=False, indent=2)}")
        logger.info(f"[任务分析] 分类结果: {json.dumps(classification, ensure_ascii=False, indent=2)}")
        logger.info("=" * 60)
        
        input_type = classification.get("type", "chat")
        
        if input_type == "chat":
            return await self._handle_chat(task, on_progress)
        
        elif input_type == "command":
            return await self.agent_cmd.handle_command(
                task, classification, files, self.conversation_history, on_progress
            )
        
        elif input_type == "skill":
            return await self.agent_skills.handle_skill(
                task, classification, files, self.conversation_history
            )
        
        else:
            return await self.agent_tool.handle_tool(
                task, classification, files, self.conversation_history, on_progress
            )
    
    async def _handle_chat(self, task: str, on_progress: callable = None) -> Dict[str, Any]:
        if on_progress:
            await on_progress({
                "status": "chatting",
                "message": "正在生成回复..."
            })
        
        response = await self.llm_client.simple_chat(task, self.conversation_history)
        
        self.conversation_history.append({
            "role": "assistant",
            "content": response
        })
        
        return {
            "success": True,
            "type": "chat",
            "response": response
        }
    
    def pause_task(self):
        self.task_status = "paused"
    
    def resume_task(self):
        if self.task_status == "paused":
            self.task_status = "processing"
    
    def cancel_task(self):
        self.task_status = "cancelled"
    
    def get_status(self) -> Dict[str, Any]:
        return {
            "status": self.task_status,
            "current_task": self.current_task,
            "conversation_length": len(self.conversation_history)
        }
