from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager
import os
import json
import asyncio
from pathlib import Path
import aiofiles
from agent import Agent
from tool_manager import ToolManager
from agent_skills import agent_skills
from session_db import session_db
from config import get_settings
import uuid
from datetime import datetime


agent = Agent()
tool_manager = ToolManager()

# 获取 agent_tool 实例
agent_tool = agent.agent_tool

# 应用优化任务管理器
app_optimization_tasks = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    await agent.initialize()
    await tool_manager.initialize()
    yield


app = FastAPI(title="老雷AI万能助手 API", version="1.0.0", lifespan=lifespan)

settings = get_settings()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载静态目录
base_dir = Path(__file__).parent
app.mount("/apps", StaticFiles(directory=str(base_dir / "apps")), name="apps")

app_mounts = {}

active_connections: Dict[str, Any] = {}
task_sessions: Dict[str, Dict[str, Any]] = {}


class FileInfo(BaseModel):
    name: str
    path: str
    size: Optional[int] = 0


class TaskRequest(BaseModel):
    task: str
    session_id: Optional[str] = None
    files: Optional[List[FileInfo]] = []


class OptimizeRequest(BaseModel):
    session_id: str
    feedback: str


class ToolConfigRequest(BaseModel):
    tool_name: str
    config: Dict[str, Any]


@app.get("/")
async def root():
    return {"message": "老雷AI万能助手 API is running", "status": "ok"}


@app.get("/api/tools")
async def get_tools():
    tools = tool_manager.get_all_tools()
    return {"tools": tools}


@app.get("/api/skills")
async def get_skills():
    skills = agent_skills.get_all_skills()
    return {"skills": skills}


@app.post("/api/skills/install")
async def install_skill(request: Dict[str, Any]):
    skill_url = request.get("url")
    if not skill_url:
        raise HTTPException(status_code=400, detail="缺少技能URL")
    
    result = await agent_skills.install_clawhub_skill(skill_url)
    return result


@app.post("/api/skills/uninstall")
async def uninstall_skill(request: Dict[str, Any]):
    skill_name = request.get("name")
    if not skill_name:
        raise HTTPException(status_code=400, detail="缺少技能名称")
    
    result = await agent_skills.uninstall_skill(skill_name)
    return result


@app.get("/api/skills/search")
async def search_skills(q: str = ""):
    result = await agent_skills.search_clawhub(q)
    return result


@app.get("/api/skills/{skill_name}/config")
async def get_skill_config(skill_name: str):
    config = agent_skills.get_skill_config(skill_name)
    if config is None:
        raise HTTPException(status_code=404, detail="技能不存在")
    if config == {}:
        raise HTTPException(status_code=404, detail="技能没有配置文件")
    return {"success": True, "config": config}


@app.put("/api/skills/{skill_name}/config")
async def update_skill_config(skill_name: str, config: Dict[str, Any]):
    success = agent_skills.save_skill_config(skill_name, config)
    if not success:
        raise HTTPException(status_code=404, detail="技能不存在或无法保存配置")
    return {"success": True}


@app.post("/api/tools/refresh")
async def refresh_tools():
    await tool_manager.scan_tools()
    await agent.agent_cmd.scan_ai_commands()
    await tool_manager.scan_system_commands()
    await tool_manager.scan_installed_software()
    tools = tool_manager.get_all_tools()
    return {
        "success": True,
        "message": "工具已刷新",
        "tools": tools,
        "system_commands": tool_manager.system_commands,
        "installed_software_count": len(tool_manager.installed_software),
        "ai_commands": agent.agent_cmd.get_ai_commands()
    }


@app.get("/api/commands")
async def get_ai_commands():
    commands = agent.agent_cmd.get_command_names()
    return {"success": True, "commands": commands}


@app.get("/api/commands/{command_name}")
async def get_ai_command(command_name: str):
    command = agent.agent_cmd.get_ai_command(command_name)
    if not command:
        raise HTTPException(status_code=404, detail="Command not found")
    return command


class CommandsRequest(BaseModel):
    commands: List[str]


@app.post("/api/commands")
async def save_ai_commands(request: CommandsRequest):
    success = await agent.agent_cmd.save_commands(request.commands)
    if success:
        return {"success": True, "message": f"已保存 {len(request.commands)} 个命令"}
    else:
        raise HTTPException(status_code=500, detail="Failed to save commands")


# 环境变量管理
CLIPATH_CFG = Path(__file__).parent / "clipath.cfg"

@app.get("/api/env-vars")
async def get_env_vars():
    """获取环境变量列表"""
    env_vars = []
    if CLIPATH_CFG.exists():
        try:
            with open(CLIPATH_CFG, 'r', encoding='utf-8') as f:
                env_vars = [line.strip() for line in f if line.strip()]
        except Exception as e:
            print(f"[环境变量] 读取失败: {e}")
    return {"success": True, "env_vars": env_vars}


class EnvVarsRequest(BaseModel):
    env_vars: List[str]

@app.post("/api/env-vars")
async def save_env_vars(request: EnvVarsRequest):
    """保存环境变量到 clipath.cfg"""
    try:
        with open(CLIPATH_CFG, 'w', encoding='utf-8') as f:
            for var in request.env_vars:
                if var.strip():
                    f.write(var.strip() + '\n')
        return {"success": True, "message": f"已保存 {len(request.env_vars)} 个环境变量"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"保存环境变量失败: {str(e)}")


@app.get("/api/tools/{tool_name}")
async def get_tool(tool_name: str):
    tool = tool_manager.get_tool(tool_name)
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    return tool


@app.post("/api/tools/{tool_name}/config")
async def update_tool_config(tool_name: str, request: ToolConfigRequest):
    success = tool_manager.update_tool_config(tool_name, request.config)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to update tool config")
    return {"success": True}


@app.post("/api/tools/{tool_name}/delete")
async def delete_tool(tool_name: str):
    result = await tool_manager.delete_tool(tool_name)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Failed to delete tool"))
    return result


class CreateToolRequest(BaseModel):
    description: str

@app.post("/api/tools/create")
async def create_tool(request: CreateToolRequest):
    """异步创建新工具"""
    try:
        description = request.description
        if not description or not description.strip():
            raise HTTPException(status_code=400, detail="工具描述不能为空")
        
        # 导入 agent_tool 模块
        from agent_tool import agent_tool
        
        # 异步创建工具
        asyncio.create_task(agent_tool.create_tool_async(description.strip()))
        
        return {
            "success": True,
            "message": "工具创建任务已提交，后台正在生成中..."
        }
    except Exception as e:
        logger.error(f"[创建工具] 失败: {e}")
        raise HTTPException(status_code=500, detail=f"创建工具失败: {str(e)}")


@app.get("/api/file")
async def get_file(path: str):
    if not path:
        raise HTTPException(status_code=404, detail="File not found")
    
    base_dir = Path(__file__).parent
    
    path = path.replace('\\', '/').strip('/')
    
    file_path = Path(path)
    if file_path.is_absolute():
        file_path = file_path.resolve()
    else:
        file_path = (base_dir / path).resolve()
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {path}")
    
    uploads_dir = base_dir / "uploads"
    ai_tools_dir = base_dir / "ai_tools"
    outputs_dir = base_dir / "outputs"
    apps_dir = base_dir / "apps"
    
    import mimetypes
    mimetypes.init()
    
    abs_uploads = os.path.abspath(str(uploads_dir)).replace('\\', '/').lower()
    abs_ai_tools = os.path.abspath(str(ai_tools_dir)).replace('\\', '/').lower()
    abs_outputs = os.path.abspath(str(outputs_dir)).replace('\\', '/').lower()
    abs_apps = os.path.abspath(str(apps_dir)).replace('\\', '/').lower()
    abs_file = os.path.abspath(str(file_path)).replace('\\', '/').lower()
    
    if not (abs_file.startswith(abs_uploads) or abs_file.startswith(abs_ai_tools) or abs_file.startswith(abs_outputs) or abs_file.startswith(abs_apps)):
        raise HTTPException(status_code=403, detail="Access denied")
    
    media_type, _ = mimetypes.guess_type(str(file_path))
    if not media_type:
        media_type = "application/octet-stream"
    
    return FileResponse(
        path=str(file_path),
        filename=file_path.name,
        media_type=media_type
    )


@app.post("/api/task/start")
async def start_task(request: TaskRequest):
    session_id = request.session_id or str(uuid.uuid4())
    
    files_list = [f.model_dump() for f in request.files] if request.files else []
    
    existing = session_db.get_session(session_id)
    if not existing:
        session_db.create_session(session_id)
    
    user_message = {
        "role": "user",
        "content": request.task,
        "files": files_list,
        "timestamp": datetime.now().isoformat()
    }
    
    task_sessions[session_id] = {
        "task": request.task,
        "status": "processing",
        "files": files_list,
        "created_at": datetime.now().isoformat(),
        "results": [],
        "output_files": [],
        "messages": [user_message]
    }
    
    async def progress_callback(progress: Dict[str, Any]):
        task_sessions[session_id]["results"].append(progress)
        task_sessions[session_id]["status"] = progress.get("status", "processing")
    
    try:
        result = await agent.process_task(
            request.task,
            files_list,
            session_id,
            on_progress=progress_callback
        )
        
        assistant_message = {
            "role": "assistant",
            "content": result,
            "timestamp": datetime.now().isoformat()
        }
        
        print(f"[DEBUG] 保存会话: session_id={session_id}")
        
        existing_session = session_db.get_session(session_id)
        print(f"[DEBUG] existing_session: {existing_session}")
        
        if existing_session and existing_session.get("messages"):
            messages = existing_session["messages"]
            messages.append(user_message)
            messages.append(assistant_message)
            print(f"[DEBUG] 追加消息后: {len(messages)} 条")
        else:
            messages = [user_message, assistant_message]
            print(f"[DEBUG] 新建消息: {len(messages)} 条")
        
        title = request.task[:30] if len(request.task) > 30 else request.task
        session_db.update_session(session_id, messages, "completed", title)
        
        task_sessions[session_id]["result"] = result
        task_sessions[session_id]["status"] = "completed" if result.get("success") else "failed"
        
        if result.get("files"):
            task_sessions[session_id]["output_files"] = result["files"]
        
        return {
            "session_id": session_id,
            "result": result
        }
    except Exception as e:
        import traceback
        error_detail = f"{str(e)}\n\nTraceback:\n{traceback.format_exc()}"
        task_sessions[session_id]["status"] = "error"
        task_sessions[session_id]["error"] = error_detail
        
        error_message = {
            "role": "assistant",
            "content": {"error": error_detail},
            "timestamp": datetime.now().isoformat()
        }
        messages = [user_message, error_message]
        session_db.update_session(session_id, messages, "error")
        
        print(f"[ERROR] Task failed: {error_detail}")
        raise HTTPException(status_code=500, detail=error_detail)


@app.get("/api/task/{session_id}/output-files")
async def get_output_files(session_id: str):
    if session_id not in task_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return {
        "session_id": session_id,
        "output_files": task_sessions[session_id].get("output_files", [])
    }


@app.post("/api/task/optimize")
async def optimize_task(request: OptimizeRequest):
    if request.session_id not in task_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    async def progress_callback(progress: Dict[str, Any]):
        task_sessions[request.session_id]["results"].append(progress)
    
    try:
        result = await agent.optimize_result(request.feedback, request.session_id, on_progress=progress_callback)
        task_sessions[request.session_id]["result"] = result
        return {"session_id": request.session_id, "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/task/pause/{session_id}")
async def pause_task(session_id: str):
    if session_id not in task_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    agent.pause_task()
    task_sessions[session_id]["status"] = "paused"
    return {"success": True, "status": "paused"}


@app.post("/api/task/resume/{session_id}")
async def resume_task(session_id: str):
    if session_id not in task_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    agent.resume_task()
    task_sessions[session_id]["status"] = "processing"
    return {"success": True, "status": "processing"}


@app.post("/api/task/cancel/{session_id}")
async def cancel_task(session_id: str):
    if session_id not in task_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    agent.cancel_task()
    task_sessions[session_id]["status"] = "cancelled"
    return {"success": True, "status": "cancelled"}


@app.get("/api/task/status/{session_id}")
async def get_task_status(session_id: str):
    if session_id not in task_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return task_sessions[session_id]


@app.get("/api/sessions")
async def get_sessions():
    sessions = session_db.get_all_sessions(50)
    return {"sessions": sessions}


@app.get("/api/session/{session_id}")
async def get_session(session_id: str):
    session = session_db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@app.put("/api/session/{session_id}/messages")
async def update_session_messages(session_id: str, messages: List[Dict]):
    success = session_db.update_session(session_id, messages)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"success": True}


@app.delete("/api/session/{session_id}")
async def delete_session(session_id: str):
    success = session_db.delete_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"success": True, "message": "Session deleted"}


@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    upload_dir = Path(__file__).parent / "uploads"
    upload_dir.mkdir(exist_ok=True)
    
    file_path = upload_dir / f"{uuid.uuid4()}_{file.filename}"
    
    async with aiofiles.open(file_path, 'wb') as f:
        content = await file.read()
        await f.write(content)
    
    return {
        "success": True,
        "filename": file.filename,
        "path": str(file_path),
        "size": len(content)
    }


@app.get("/api/files/{filename}")
async def get_file(filename: str):
    file_path = Path(__file__).parent / "uploads" / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(file_path)


@app.get("/api/system/commands")
async def get_system_commands():
    return {"commands": tool_manager.system_commands}


@app.get("/api/system/software")
async def get_installed_software():
    return {"software": tool_manager.installed_software}


@app.get("/api/apps")
async def list_apps():
    from agent_app import list_apps
    apps = list_apps()
    return {"apps": apps}


@app.get("/api/apps/{app_id}")
async def get_app_detail(app_id: str):
    from agent_app import get_app
    app = get_app(app_id)
    if app is None:
        raise HTTPException(status_code=404, detail="App not found")
    return {"app": app}


@app.delete("/api/apps/{app_id}")
async def delete_app(app_id: str):
    from agent_app import delete_app
    success = delete_app(app_id)
    if not success:
        raise HTTPException(status_code=404, detail="App not found")
    return {"success": True}


# 应用创建任务管理器
app_creation_tasks = {}


async def run_app_creation(app_id: str, description: str, app_dir: Path):
    """后台执行应用创建任务"""
    from agent_app import generate_app_code, AppCreator
    from llm_client import LLMClient
    import json

    try:
        llm_client = LLMClient()

        # 更新任务状态为生成中
        app_creation_tasks[app_id] = {
            "status": "generating",
            "progress": 0,
            "message": "正在生成应用代码...",
            "started_at": datetime.now().isoformat()
        }

        # 生成应用代码
        app_result = await generate_app_code(
            task=description,
            app_description=description,
            llm_client=llm_client
        )

        # 更新任务状态为创建文件中
        app_creation_tasks[app_id]["status"] = "creating_files"
        app_creation_tasks[app_id]["progress"] = 50
        app_creation_tasks[app_id]["message"] = "正在创建应用文件..."

        # 创建应用文件
        creator = AppCreator()
        app_files = app_result.get("files", {})
        version = "1"

        for file_name, file_content in app_files.items():
            file_path = app_dir / file_name
            file_path.parent.mkdir(parents=True, exist_ok=True)

            content = file_content
            if isinstance(file_content, dict):
                try:
                    content = json.dumps(file_content, indent=2, ensure_ascii=False)
                except:
                    pass
            elif isinstance(file_content, str):
                content = file_content.strip()

            # 如果是 index.html，添加版本号
            if file_name == "index.html":
                content = creator._add_version_to_html(content, version)

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)

        # 更新 app.json
        metadata_file = app_dir / "app.json"
        with open(metadata_file, 'r', encoding='utf-8') as f:
            metadata = json.load(f)

        metadata["files"] = list(app_files.keys())
        metadata["status"] = "completed"
        metadata["updated_at"] = datetime.now().isoformat()

        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

        # 更新任务状态为完成
        app_creation_tasks[app_id] = {
            "status": "completed",
            "progress": 100,
            "message": "应用创建完成",
            "completed_at": datetime.now().isoformat()
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        # 更新任务状态为失败
        app_creation_tasks[app_id] = {
            "status": "failed",
            "progress": 0,
            "message": f"创建失败: {str(e)}",
            "failed_at": datetime.now().isoformat(),
            "error": str(e)
        }


@app.post("/api/apps/create")
async def create_new_app(request: dict):
    """创建新应用 - 立即返回应用ID，后台异步创建文件"""
    from agent_app import AppCreator
    from llm_client import LLMClient
    from pathlib import Path
    import json
    import re

    description = request.get("description", "")
    if not description:
        raise HTTPException(status_code=400, detail="应用描述不能为空")

    try:
        # 使用 LLM 将中文描述翻译成英文应用名
        llm_client = LLMClient()
        translation_messages = [
            {"role": "system", "content": "You are a helpful assistant. Translate the following Chinese app description into a short English app name (one word, lowercase). Only return the English word, nothing else."},
            {"role": "user", "content": f"Description: {description}"}
        ]

        try:
            response = await llm_client.chat(translation_messages)
            english_name = response.get("content", "").strip().lower()
            # 清理英文名称，只保留字母
            english_name = re.sub(r'[^a-z]', '', english_name)
            if not english_name:
                english_name = "app"
        except Exception as e:
            print(f"[创建应用] 翻译失败，使用默认名称: {e}")
            english_name = "app"

        # 生成应用目录名（英文+时间戳，全小写）
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        app_id = f"{english_name}_{timestamp}"

        app_creator = AppCreator()
        app_dir = app_creator.apps_dir / app_id
        app_dir.mkdir(parents=True, exist_ok=True)

        # 创建初始的 app.json
        metadata = {
            "app_name": english_name,
            "app_type": "html5",
            "description": description,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "version": "1",
            "run_command": "直接打开 index.html",
            "install_command": "",
            "files": [],
            "status": "creating"
        }

        metadata_file = app_dir / "app.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

        # 初始化创建任务状态
        app_creation_tasks[app_id] = {
            "status": "creating",
            "progress": 0,
            "message": "开始创建应用...",
            "started_at": datetime.now().isoformat()
        }

        # 后台异步创建应用文件
        asyncio.create_task(run_app_creation(app_id, description, app_dir))

        return {
            "success": True,
            "message": "应用创建请求已提交，正在后台处理",
            "app_id": app_id,
            "status": "creating"
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"创建应用失败: {str(e)}")


@app.get("/api/apps/{app_id}/create/status")
async def get_create_status(app_id: str):
    """获取应用创建状态"""
    if app_id not in app_creation_tasks:
        return {
            "status": "not_found",
            "message": "没有找到该应用的创建任务"
        }

    return {
        "success": True,
        "status": app_creation_tasks[app_id]
    }


async def run_app_optimization(app_id: str, feedback: str, app_info: dict):
    """后台执行应用优化任务"""
    from agent_app import optimize_app_code, AppCreator
    from llm_client import LLMClient
    from pathlib import Path
    import json

    try:
        llm_client = LLMClient()

        # 更新任务状态为进行中
        app_optimization_tasks[app_id] = {
            "status": "optimizing",
            "feedback": feedback,
            "progress": 0,
            "message": "开始优化...",
            "started_at": datetime.now().isoformat()
        }

        async def progress_callback(progress_info):
            """进度回调"""
            app_optimization_tasks[app_id]["progress"] = progress_info
            app_optimization_tasks[app_id]["message"] = f"正在优化: {progress_info.get('filename', '')}"

        # 调用优化函数生成优化后的代码
        optimized_result = await optimize_app_code(
            app_id=app_id,
            feedback=feedback,
            app_info=app_info,
            llm_client=llm_client,
            on_progress=progress_callback
        )

        # 在原应用目录上更新文件
        app_path = app_info.get("app_path", "")
        app_dir = Path(app_path)
        if not app_dir.exists():
            raise Exception("应用目录不存在")

        # 获取原版本号并+1
        original_version = app_info.get("version", "0")
        try:
            new_version = str(int(original_version) + 1)
        except:
            new_version = "1"

        # 更新文件
        creator = AppCreator()
        app_files = optimized_result.get("files", {})
        updated_files = []

        for file_name, file_content in app_files.items():
            file_path = app_dir / file_name
            file_path.parent.mkdir(parents=True, exist_ok=True)

            content = file_content
            if isinstance(file_content, dict):
                try:
                    content = json.dumps(file_content, indent=2, ensure_ascii=False)
                except:
                    pass
            elif isinstance(file_content, str):
                content = file_content.strip()

            # 如果是 index.html，添加版本号
            if file_name == "index.html":
                content = creator._add_version_to_html(content, new_version)

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)

            updated_files.append({
                "name": file_name,
                "path": str(file_path)
            })

        # 更新元数据
        metadata_file = app_dir / "app.json"
        metadata = {
            "app_name": app_info.get("app_name", "应用"),
            "app_type": app_info.get("app_type", "html5"),
            "description": f"{app_info.get('description', '')}\n\n优化：{feedback}",
            "created_at": app_info.get("created_at", ""),
            "updated_at": datetime.now().isoformat(),
            "version": new_version,
            "run_command": app_info.get("run_command", ""),
            "install_command": app_info.get("install_command", ""),
            "files": [f["name"] for f in updated_files]
        }

        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

        # 更新任务状态为完成
        app_optimization_tasks[app_id] = {
            "status": "completed",
            "feedback": feedback,
            "progress": 100,
            "message": "优化完成",
            "completed_at": datetime.now().isoformat(),
            "new_version": new_version
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        # 更新任务状态为失败
        app_optimization_tasks[app_id] = {
            "status": "failed",
            "feedback": feedback,
            "progress": 0,
            "message": f"优化失败: {str(e)}",
            "failed_at": datetime.now().isoformat(),
            "error": str(e)
        }


@app.post("/api/apps/{app_id}/optimize")
async def optimize_app(app_id: str, request: dict):
    """提交应用优化请求 - 立即返回，后台异步执行"""
    from agent_app import get_app

    app_info = get_app(app_id)
    if app_info is None:
        raise HTTPException(status_code=404, detail="App not found")

    feedback = request.get("feedback", "")
    if not feedback:
        raise HTTPException(status_code=400, detail="优化反馈不能为空")

    # 检查是否已有正在进行的优化任务
    if app_id in app_optimization_tasks:
        task = app_optimization_tasks[app_id]
        if task.get("status") == "optimizing":
            return {
                "success": False,
                "message": "该应用正在优化中，请稍后再试",
                "task": task
            }

    # 立即返回响应，后台执行优化
    asyncio.create_task(run_app_optimization(app_id, feedback, app_info))

    return {
        "success": True,
        "message": "优化请求已提交，正在后台处理",
        "app_id": app_id,
        "status": "optimizing"
    }


@app.get("/api/apps/{app_id}/optimize/status")
async def get_optimize_status(app_id: str):
    """获取应用优化状态"""
    if app_id not in app_optimization_tasks:
        return {
            "status": "not_found",
            "message": "没有找到该应用的优化任务"
        }

    return {
        "success": True,
        "status": app_optimization_tasks[app_id]
    }


import socket


def find_available_port(start_port: int = 5000, max_attempts: int = 100) -> int:
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('', port))
                return port
        except OSError:
            continue
    return start_port


def is_port_in_use(port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('', port))
            return False
    except OSError:
        return True





if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.SERVER_HOST, port=settings.SERVER_PORT)
