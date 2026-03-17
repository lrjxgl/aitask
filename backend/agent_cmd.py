from typing import Dict, List, Any, Optional, Callable
from pathlib import Path
import logging
import os
import re
import json
import shutil
import asyncio
from datetime import datetime

logger = logging.getLogger(__name__)


class AgentCmd:
    def __init__(self, tool_manager, llm_client=None, commands_dir: str = None):
        self.tool_manager = tool_manager
        self.llm_client = llm_client
        
        if commands_dir is None:
            self.commands_dir = Path(__file__).parent / "ai_commands"
        else:
            self.commands_dir = Path(commands_dir)
        
        self.ai_commands: Dict[str, Dict[str, Any]] = {}
    
    async def initialize(self):
        self.commands_dir.mkdir(parents=True, exist_ok=True)
        await self.scan_ai_commands()
    
    async def scan_ai_commands(self):
        self.ai_commands.clear()
        
        if not self.commands_dir.exists():
            return
        
        for cmd_file in self.commands_dir.iterdir():
            if cmd_file.is_file() and cmd_file.suffix == '.md':
                cmd_info = self._load_command_info(cmd_file)
                if cmd_info:
                    self.ai_commands[cmd_info["name"]] = cmd_info
    
    def _load_command_info(self, cmd_file: Path) -> Optional[Dict[str, Any]]:
        try:
            with open(cmd_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            lines = content.strip().split('\n')
            cmd_name = cmd_file.stem
            description = ""
            examples = []
            template = ""
            
            for line in lines:
                line = line.strip()
                if line.startswith("命令：") or line.startswith("系统命令："):
                    cmd_name = line.replace("命令：", "").replace("系统命令：", "").strip()
                elif line.startswith("描述：") or line.startswith("说明："):
                    description = line.replace("描述：", "").replace("说明：", "").strip()
                elif line.startswith("示例：") or line.startswith("例子："):
                    examples.append(line.replace("示例：", "").replace("例子：", "").strip())
                elif line.startswith("模板："):
                    template = line.replace("模板：", "").strip()
            
            return {
                "name": cmd_name,
                "file": str(cmd_file),
                "description": description or content[:200],
                "examples": examples,
                "template": template,
                "available": shutil.which(cmd_name) is not None
            }
        except Exception:
            return None
    
    def get_ai_commands(self) -> List[Dict[str, Any]]:
        return list(self.ai_commands.values())

    def get_ai_command(self, name: str) -> Optional[Dict[str, Any]]:
        return self.ai_commands.get(name)

    def get_command_names(self) -> List[str]:
        """获取所有命令名称列表"""
        # 从用户命令文件加载
        commands_file = self.commands_dir / "user_commands.txt"
        if commands_file.exists():
            try:
                with open(commands_file, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                # 过滤空行并返回
                return [line.strip() for line in lines if line.strip()]
            except Exception as e:
                logger.error(f"[命令管理] 读取命令文件失败: {e}")
        return []

    async def save_commands(self, commands: List[str]) -> bool:
        """保存命令列表到文件"""
        try:
            # 保存到文本文件，每行一个命令
            commands_file = self.commands_dir / "user_commands.txt"
            with open(commands_file, 'w', encoding='utf-8') as f:
                for cmd in commands:
                    f.write(f"{cmd}\n")

            logger.info(f"[命令管理] 已保存 {len(commands)} 个命令到 {commands_file}")
            return True
        except Exception as e:
            logger.error(f"[命令管理] 保存命令失败: {e}")
            return False
    
    def get_user_commands_text(self) -> str:
        """读取用户命令文件内容"""
        commands_file = self.commands_dir / "user_commands.txt"
        if commands_file.exists():
            try:
                with open(commands_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                return content.strip()
            except Exception as e:
                logger.error(f"[命令管理] 读取用户命令文件失败: {e}")
        return ""

    async def generate_command(
        self,
        user_input: str,
        system_info: Dict[str, Any] = None,
        files: List[Dict[str, Any]] = None,
        conversation_history: List[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        # 读取系统命令（来自.md文件）
        ai_commands = self.get_ai_commands()

        # 读取用户自定义命令
        user_commands_text = self.get_user_commands_text()

        ai_commands_str = ""

        # 添加系统命令
        if ai_commands:
            available_cmds = [cmd for cmd in ai_commands if cmd.get("available")]
            if available_cmds:
                ai_commands_str = "\n\n**可用系统命令：**\n" + "\n".join([
                    f"- {cmd['name']}: {cmd.get('description', '')[:50]}"
                    for cmd in available_cmds[:10]
                ])

        # 添加用户自定义命令
        if user_commands_text:
            ai_commands_str += "\n\n**用户自定义命令：**\n" + user_commands_text
        
        files_str = ""
        if files:
            files_str = "\n\n**附件文件：**\n" + "\n".join([
                f"- {f.get('name', 'unknown')}: {f.get('path', '')}"
                for f in files
            ])
        
        os_type = "Windows" if system_info and system_info.get('os') == 'nt' else "Linux/Mac"
        
     
        outputs_path = Path(__file__).parent / "outputs" 
        output_dir = str(outputs_path.absolute())
        output_dir_str = ""
        if output_dir:
            output_dir_str = f"\n\n**输出目录：** {output_dir} (生成的文件请保存到此目录)"
        # 一时间戳命名
        basename = datetime.now().strftime("%Y%m%d_%H%M%S")
        system_prompt = f"""你是一个命令行专家。根据用户的实际需求生成准确的系统命令。

**系统环境：** {os_type}
{ai_commands_str}
{files_str}
{output_dir_str}

**重要规则：**
1. 必须根据用户的具体需求生成命令，不要生成无关命令
2. 有附件文件时，命令中必须使用文件的实际路径
3. 如果命令会生成输出文件，文件名称开头必须以{basename}开头，必须在output_files中明确列出文件名
4. 只返回JSON，不要任何解释

**命令示例：**
- 用户需求"查看当前目录" → {{"command": "cd", "description": "显示当前目录", "output_files": []}}
- 用户需求"用ffmpeg把图片转png"且有附件1.jpg → {{"command": "ffmpeg -i \\"附件路径\\" \\"输出目录/输出文件.png\\"", "description": "使用ffmpeg转换图片格式", "output_files": ["输出文件.png"]}}
- 用户需求"新建docx文档" → {{"command": "python ...生成docx...", "description": "创建Word文档", "output_files": ["document.docx"]}}
- 用户需求"列出文件" → {{"command": "dir", "description": "列出当前目录文件", "output_files": []}}

返回JSON格式：
{{"command": "命令", "description": "说明", "output_files": ["文件名1", "文件名2"]}}"""

        messages = [
            {"role": "system", "content": system_prompt}
        ]
        
        if conversation_history:
            for msg in conversation_history[-6:]:
                if msg.get("role") in ["user", "assistant"]:
                    content = msg.get("content", "")
                    if isinstance(content, str):
                        messages.append({"role": msg["role"], "content": content})
        
        messages.append({"role": "user", "content": user_input})

        response = await self.llm_client.chat(messages)
        
        content = response.get("content", "") if response else ""
        if not content:
            print(f"[generate_command] LLM返回为空")
            return self._default_command(system_info)
        
        content = content.strip()
        print(f"[generate_command] LLM原始返回: {content}")
        
        try:
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                parts = content.split("```")
                if len(parts) >= 2:
                    content = parts[1].strip()
                    if content.startswith("python") or content.startswith("json"):
                        content = content.split("\n", 1)[1] if "\n" in content else content
            
            content = content.strip()
            print(f"[generate_command] 处理后内容: {content}")
            
            if not (content.startswith("{") and content.endswith("}")):
                print(f"[generate_command] 内容不是有效JSON对象")
                return self._default_command(system_info)
            
            result = json.loads(content)
            
            if not result.get("command"):
                print(f"[generate_command] 结果缺少command字段: {result}")
                return self._default_command(system_info)
            
            print(f"[generate_command] 成功解析命令: {result}")
            return result
            
        except json.JSONDecodeError as e:
            print(f"[generate_command] JSON解析失败: {e}")
            return self._default_command(system_info)
        except Exception as e:
            print(f"[generate_command] 处理异常: {e}")
            return self._default_command(system_info)
    
    def _default_command(self, system_info: Dict[str, Any] = None) -> Dict[str, Any]:
        if system_info and system_info.get('os') == 'nt':
            return {"command": "echo %cd%", "description": "显示当前工作目录"}
        else:
            return {"command": "pwd", "description": "显示当前工作目录"}

    async def execute_command(
        self,
        task: str,
        command: str,
        command_desc: str,
        cmd_output_files: List[str] = None,
        files: List[Dict[str, Any]] = None,
        on_progress: Callable = None
    ) -> Dict[str, Any]:
        from agent import get_file_url
        
        logger.info(f"[命令生成] 用户需求: {task}")
        logger.info(f"[命令生成] 生成命令: {command}")
        logger.info(f"[命令生成] 命令说明: {command_desc}")
        logger.info(f"[命令生成] 输出文件: {cmd_output_files}")
    
        logger.info(f"[命令执行] 命令: {command}")
        logger.info(f"[命令执行] 说明: {command_desc}")
        
        if on_progress:
            await on_progress({
                "status": "executing_command",
                "message": f"执行命令：{command}",
                "command": command,
                "description": command_desc
            })
        
        if command.strip().lower().startswith("pip install "):
            package_name = command.strip()[12:].strip()
            logger.info(f"[Pip安装] 安装包: {package_name}")
            cmd_result = await self.tool_manager.install_pip_package(package_name)
        else:
            cmd_result = await self.tool_manager.execute_system_command(command)
        
        logger.info(f"[命令执行] 结果: {json.dumps(cmd_result, ensure_ascii=False, indent=2)}")
        
        result_files = []
        if cmd_result.get("success"):
            if cmd_output_files:
                outputs_dir = Path(__file__).parent / "outputs"
                for fname in cmd_output_files:
                    output_path = outputs_dir / fname
                    if output_path.exists():
                        result_files.append({
                            "name": fname,
                            "path": str(output_path),
                            "size": output_path.stat().st_size
                        })
            else:
                output_files = self._find_output_files(command, files)
                if output_files:
                    result_files = output_files
            
            if result_files:
                logger.info(f"[命令执行] 生成文件: {result_files}")
        
        for f in result_files:
            if 'path' in f:
                f['url'] = get_file_url(f['path'])
        
        response_text = ""
        if cmd_result.get("success"):
            response_text = f"命令执行成功\n{cmd_result.get('output', '')}"
            if result_files:
                response_text += f"\n生成文件: {len(result_files)} 个"
        else:
            response_text = f"命令执行失败：{cmd_result.get('error', '未知错误')}"
        
        return {
            "success": cmd_result.get("success", False),
            "type": "command",
            "command": command,
            "description": command_desc,
            "result": cmd_result,
            "response": "```\n"+command+"\n```\n"+response_text,
            "files": result_files
        }

    def _find_output_files(self, command: str, input_files: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        from agent import get_file_url
        
        output_files = []
        
        if not input_files:
            return output_files
        
        cmd_lower = command.lower()
        
        output_patterns = []
        
        video_exts = ['.mp4', '.webm', '.mov', '.avi', '.mkv']
        audio_exts = ['.mp3', '.wav', '.aac', '.flac', '.m4a']
        image_exts = ['.png', '.jpg', '.jpeg', '.gif', '.webp']
        doc_exts = ['.docx', '.pdf', '.xlsx', '.pptx', '.txt', '.md', '.html', '.json', '.xml', '.csv']
        
        for ext in video_exts + audio_exts + image_exts + doc_exts:
            if ext in cmd_lower:
                output_patterns.append(ext)
        
        if not output_patterns:
            if "video" in cmd_lower or ".mp4" in cmd_lower:
                output_patterns = ['.mp4', '.webm']
            elif "audio" in cmd_lower:
                output_patterns = ['.mp3', '.wav', '.aac']
            elif "ffmpeg" in cmd_lower:
                output_patterns = ['.png', '.jpg']
            elif "docx" in cmd_lower or "document" in cmd_lower:
                output_patterns = ['.docx']
            elif "pdf" in cmd_lower:
                output_patterns = ['.pdf']
            elif "excel" in cmd_lower or "xlsx" in cmd_lower:
                output_patterns = ['.xlsx']
            elif "html" in cmd_lower or "web" in cmd_lower:
                output_patterns = ['.html']
        
        outputs_dir = Path(__file__).parent / "outputs"
        outputs_dir.mkdir(parents=True, exist_ok=True)
        
        output_name_match = re.search(r'["\']?([^\s"\']+\.(?:mp4|webm|mov|mp3|wav|aac|png|jpg|jpeg|gif|docx|pdf|xlsx|pptx|txt|md|html|json|xml|csv))["\']?\s*$', command, re.IGNORECASE)
        
        if output_name_match:
            output_filename = output_name_match.group(1)
            output_path = outputs_dir / output_filename
            if output_path.exists():
                output_files.append({
                    "name": output_filename,
                    "path": str(output_path),
                    "size": output_path.stat().st_size,
                    "url": get_file_url(str(output_path))
                })
        
        if not output_files and output_patterns:
            for pattern in output_patterns:
                matching_files = list(outputs_dir.glob(f"*{pattern}"))
                if matching_files:
                    for f in sorted(matching_files, key=lambda x: x.stat().st_mtime, reverse=True)[:3]:
                        output_files.append({
                            "name": f.name,
                            "path": str(f),
                            "size": f.stat().st_size,
                            "url": get_file_url(str(f))
                        })
        
        return output_files
    
    async def handle_command(
        self,
        task: str,
        classification: Dict,
        files: List[Dict] = None,
        conversation_history: List[Dict] = None,
        on_progress: Callable = None
    ) -> Dict[str, Any]:
        command = classification.get("command")
        command_desc = classification.get("command_description", "")
        cmd_output_files = []
        
        if not command:
            if on_progress:
                await on_progress({
                    "status": "generating_command",
                    "message": "正在生成命令..."
                })
            
            system_info = self.tool_manager.get_system_info()
            
            cmd_gen_result = await self.generate_command(
                task, system_info, files, conversation_history
            )
            command = cmd_gen_result.get("command")
            command_desc = cmd_gen_result.get("description", "")
            cmd_output_files = cmd_gen_result.get("output_files", [])
        
        cmd_result = await self.execute_command(
            task=task,
            command=command,
            command_desc=command_desc,
            cmd_output_files=cmd_output_files,
            files=files,
            on_progress=on_progress
        )
        
        return cmd_result
