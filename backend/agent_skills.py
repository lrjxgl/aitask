import os
import json
import asyncio
import subprocess
import shutil
import logging
import sys
import shutil as shutil_module
from pathlib import Path
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)

SKILLS_DIR = Path(__file__).parent / "skills"


def find_executable(name: str) -> Optional[str]:
    """查找可执行文件路径"""
    node_paths = [
        r"F:\Program Files\nodejs",
        r"C:\Program Files\nodejs",
    ]
    
    if sys.platform == 'win32':
        for base_path in node_paths:
            if name == "npx":
                exe_path = os.path.join(base_path, "npx.cmd")
            elif name == "node":
                exe_path = os.path.join(base_path, "node.exe")
            else:
                exe_path = os.path.join(base_path, f"{name}.exe")
            
            if os.path.exists(exe_path):
                return exe_path
        
        for ext in ['', '.cmd', '.bat', '.exe']:
            test_name = name + ext
            path = shutil_module.which(test_name)
            if path:
                return path
        
        result = subprocess.run(
            f'where {name}',
            shell=True,
            capture_output=True,
            text=True
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip().split('\n')[0]
    else:
        if shutil_module.which(name):
            return name
    
    return None


class AgentSkills:
    def __init__(self):
        self.skills_dir = SKILLS_DIR
        self._ensure_skills_dir()
    
    def _ensure_skills_dir(self):
        self.skills_dir.mkdir(parents=True, exist_ok=True)
    
    def get_all_skills(self) -> List[Dict[str, Any]]:
        skills = []
        if not self.skills_dir.exists():
            return skills
        
        for item in self.skills_dir.iterdir():
            if item.is_dir():
                skill_info = self.get_skill_info(item.name)
                if skill_info:
                    skills.append(skill_info)
        
        return skills
    
    def get_skill_info(self, skill_name: str) -> Optional[Dict[str, Any]]:
        skill_path = self.skills_dir / skill_name
        if not skill_path.exists():
            return None
        
        info = None
        
        # 优先读取 SKILL.md 的元数据
        skill_md_file = skill_path / "SKILL.md"
        if skill_md_file.exists():
            try:
                with open(skill_md_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                info = self._parse_skill_md(content)
            except Exception as e:
                logger.error(f"[技能] 读取SKILL.md失败 {skill_name}: {e}")
        
        # 如果 SKILL.md 不存在或解析失败，尝试读取 skill.json 或 skill-info.json
        if not info:
            skill_file = skill_path / "skill.json"
            if not skill_file.exists():
                skill_file = skill_path / "skill-info.json"
            
            if skill_file.exists():
                try:
                    with open(skill_file, 'r', encoding='utf-8') as f:
                        info = json.load(f)
                except Exception as e:
                    logger.error(f"[技能] 读取技能信息失败 {skill_name}: {e}")
        
        if not info:
            info = {}
        
        config_file = skill_path / "config.json"
        info["has_config"] = config_file.exists()
        
        return info
    
    def get_skill_config(self, skill_name: str) -> Optional[Dict[str, Any]]:
        skill_path = self.skills_dir / skill_name
        if not skill_path.exists():
            return None
        
        config_file = skill_path / "config.json"
        if not config_file.exists():
            return {}
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"[技能] 读取配置失败 {skill_name}: {e}")
            return {}
    
    def save_skill_config(self, skill_name: str, config: Dict[str, Any]) -> bool:
        skill_path = self.skills_dir / skill_name
        if not skill_path.exists():
            return False
        
        config_file = skill_path / "config.json"
        try:
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            logger.error(f"[技能] 保存配置失败 {skill_name}: {e}")
            return False
    
    def _parse_skill_md(self, content: str) -> Optional[Dict[str, Any]]:
        import re
        
        front_matter_pattern = r'^---\s*\n(.*?)\n---\s*\n'
        match = re.match(front_matter_pattern, content, re.DOTALL)
        
        if not match:
            return None
        
        front_matter = match.group(1)
        
        info = {}
        lines = front_matter.split('\n')
        i = 0
        while i < len(lines):
            line = lines[i]
            if ':' in line:
                key, value = line.split(':', 1)
                key = key.strip()
                value = value.strip()
                
                # 移除值两端的引号（单引号或双引号）
                value = value.strip('"\'')
                
                if value == '|':
                    value_lines = []
                    i += 1
                    while i < len(lines):
                        next_line = lines[i]
                        if next_line.startswith(' ') or next_line.startswith('\t'):
                            value_lines.append(next_line.strip())
                            i += 1
                        else:
                            break
                    value = ' '.join(value_lines).strip()
                    i -= 1
                elif value.endswith('|'):
                    value_lines = [value.rstrip('|')]
                    i += 1
                    while i < len(lines):
                        next_line = lines[i].strip()
                        if next_line:
                            value_lines.append(next_line)
                            i += 1
                        else:
                            break
                    value = ' '.join(value_lines).strip()
                    i -= 1
                
                # 再次移除可能的引号
                value = value.strip('"\'')
                
                if key == 'keywords' and isinstance(value, str) and ',' in value:
                    info[key] = [k.strip().strip('"\'') for k in value.split(',') if k.strip()]
                elif key == 'description':
                    info[key] = value
                elif key and value:
                    info[key] = value
            i += 1
        
        return info if info else None
    
    async def execute_skill(
        self,
        skill_name: str,
        task_or_params: Any,
        files: List[Dict[str, Any]] = None,
        conversation_history: List[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        if isinstance(task_or_params, dict):
            task = task_or_params.get("text", "")
            params = task_or_params
        else:
            task = task_or_params
            params = {"text": task}
        
        if conversation_history:
            context_messages = [msg for msg in conversation_history if msg.get("role") == "assistant"]
            if context_messages:
                params["context"] = context_messages[-1].get("content", "")
        
        try:
            skill_path = self.skills_dir / skill_name
            if not skill_path.exists():
                return {
                    "success": False,
                    "error": f"技能 {skill_name} 不存在"
                }
            
            main_file = skill_path / "main.py"
            if not main_file.exists():
                main_file = skill_path / "skill.py"
            
            skill_info = self.get_skill_info(skill_name)
            if not main_file.exists():
                if skill_info and skill_info.get("main"):
                    main_file = skill_path / skill_info["main"]
            
            if not main_file.exists():
                return {
                    "success": False,
                    "error": f"技能 {skill_name} 没有主程序文件"
                }
            
            import sys
            import os
            python_exe = sys.executable
            
            # 获取包含 clipath.cfg 的环境变量
            from tool_manager import get_env_with_clipath
            env = get_env_with_clipath()
            
            is_js = main_file.suffix == '.js'
            if is_js:
                node_path = find_executable("node")
                if not node_path:
                    return {
                        "success": False,
                        "error": "未安装 Node.js，无法执行 JS 技能"
                    }
                
                js_args = self._convert_task_to_js_args(task, skill_info, params)
                cmd = f'"{node_path}" "{main_file}" {js_args}'
                logger.info(f"[技能执行] JS命令: {cmd}")
                
                process = await asyncio.create_subprocess_shell(
                    cmd,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=str(skill_path),
                    env=env
                )
                
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=300
                )
                
                output = stdout.decode('utf-8', errors='replace')
                error = stderr.decode('utf-8', errors='replace')
                
                if process.returncode == 0:
                    return {
                        "success": True,
                        "output": output,
                        "error": None
                    }
                else:
                    return {
                        "success": False,
                        "output": None,
                        "error": error or output
                    }
            else:
                cmd = f'"{python_exe}" "{main_file}"'
                process = await asyncio.create_subprocess_shell(
                    cmd,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=str(skill_path),
                    env=env
                )
            
            params = {
                "task": task,
                "files": files or []
            }
            
            input_data = json.dumps(params, ensure_ascii=False).encode('utf-8')
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(input=input_data),
                timeout=300
            )
            
            output = stdout.decode('utf-8', errors='replace')
            error = stderr.decode('utf-8', errors='replace')
            
            if process.returncode == 0:
                try:
                    result = json.loads(output)
                    return result
                except json.JSONDecodeError:
                    return {
                        "success": True,
                        "output": output,
                        "error": None
                    }
            else:
                return {
                    "success": False,
                    "output": None,
                    "error": error or output
                }
        except asyncio.TimeoutError:
            return {
                "success": False,
                "error": "技能执行超时"
            }
        except Exception as e:
            logger.error(f"[技能] 执行异常: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def extract_skill_params(
        self, 
        skill_name: str, 
        user_input: str, 
        skill_md_content: str, 
        conversation_history: List[Dict] = None
    ) -> Dict[str, Any]:
        from llm_client import LLMClient
        llm = LLMClient()
        
        history_context = ""
        if conversation_history:
            history_lines = []
            for msg in conversation_history:
                role = "用户" if msg.get("role") == "user" else "助手"
                content = msg.get("content", "")
                history_lines.append(f"{role}: {content}")
            history_context = "\n\n## 对话历史\n" + "\n".join(history_lines)
        
        prompt = f"""你是一个技能参数提取专家。根据用户的输入和技能的文档，提取执行技能所需的参数。

## 技能文档
{skill_md_content}
{history_context}

## 用户输入
{user_input}

## 任务
请从用户输入中提取技能执行所需的参数。返回JSON格式：
{{
    "text": "要转换的文本内容",
    ...
}}"""

        try:
            result = await llm.chat([{"role": "user", "content": prompt}])
            content = result.get("content", "{}")
            
            import re
            json_match = re.search(r'\{[\s\S]*\}', content)
            if json_match:
                params = json.loads(json_match.group())
                return params
            
            return {"text": user_input}
        except Exception as e:
            logger.error(f"[技能参数提取] 失败: {e}")
            return {"text": user_input}
    
    async def analyze_skill_result(
        self, 
        skill_name: str, 
        user_input: str, 
        skill_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        from llm_client import LLMClient
        llm = LLMClient()
        
        if not skill_result.get("success"):
            return {
                "success": False,
                "message": skill_result.get("error", "执行失败"),
                "content": skill_result.get("output", "")
            }
        
        output = skill_result.get("output", "")
        
        prompt = f"""你是一个技能结果分析专家。根据用户的原始需求和技能执行结果，提取用户真正需要的内容。

## 用户原始需求
{user_input}

## 技能执行结果
{output}

## 任务
分析技能执行结果，提取用户真正需要的内容。

返回JSON格式：
{{
    "success": true/false,
    "message": "用户需要的内容（直接是提取出的内容，如文件路径、提取的文本等）",
    "files": ["文件路径列表，如果有的话"]
}}"""

        try:
            result = await llm.chat([{"role": "user", "content": prompt}])
            content = result.get("content", "{}")
            
            import re
            json_match = re.search(r'\{[\s\S]*\}', content)
            if json_match:
                analyzed = json.loads(json_match.group())
                return analyzed
            
            return {
                "success": True,
                "message": output,
                "files": []
            }
        except Exception as e:
            logger.error(f"[技能结果分析] 失败: {e}")
            return {
                "success": True,
                "message": output,
                "files": []
            }
    
    async def match_skill(self, task: str, available_skills: List[Dict]) -> Optional[str]:
        """
        使用 AI 分析任务描述，匹配最合适的技能
        
        参数:
            task: 用户任务描述
            available_skills: 可用技能列表
            
        返回:
            匹配的技能名称，如果没有匹配则返回 None
        """
        if not available_skills:
            return None
        
        # 首先尝试关键词匹配（快速路径）
        task_lower = task.lower()
        for skill in available_skills:
            skill_name = skill.get('name', '').lower()
            # 如果任务中直接包含技能名，直接匹配
            if skill_name and skill_name in task_lower:
                return skill.get('name')
            
            # 关键词匹配
            keywords = skill.get('keywords', [])
            if isinstance(keywords, str):
                keywords = [keywords]
            for keyword in keywords:
                if keyword.lower() in task_lower:
                    return skill.get('name')
        
        # 使用 AI 分析技能描述进行匹配
        try:
            from llm_client import LLMClient
            llm_client = LLMClient()
            
            # 构建技能描述列表
            skills_desc = []
            for skill in available_skills:
                name = skill.get('name', '')
                desc = skill.get('description', '')
                skills_desc.append(f"- {name}: {desc}")
            
            skills_text = '\n'.join(skills_desc)
            
            prompt = f"""你是一个技能匹配专家。请分析用户的任务描述，从以下可用技能中选择最合适的一个。

可用技能列表：
{skills_text}

用户任务：
{task}

请根据技能描述，选择最匹配用户任务的一个技能名称。
只返回技能名称，不要有任何其他解释。如果没有匹配的技能，返回 "none"。"""

            response = await llm_client.chat([
                {"role": "system", "content": "你是一个专门匹配用户任务和技能描述的助手。只返回技能名称，不要解释。"},
                {"role": "user", "content": prompt}
            ])
            
            result = response.get("content", "").strip().lower()
            
            # 清理结果，移除可能的引号
            result = result.strip('"\'')
            
            if result and result != "none":
                # 验证返回的技能名是否在可用技能列表中
                for skill in available_skills:
                    if skill.get('name', '').lower() == result:
                        logger.info(f"[技能匹配] AI 匹配到技能: {skill.get('name')}")
                        return skill.get('name')
                
                # 模糊匹配
                for skill in available_skills:
                    skill_name = skill.get('name', '').lower()
                    if result in skill_name or skill_name in result:
                        logger.info(f"[技能匹配] AI 模糊匹配到技能: {skill.get('name')}")
                        return skill.get('name')
            
            logger.info(f"[技能匹配] AI 未匹配到合适技能")
            return None
            
        except Exception as e:
            logger.error(f"[技能匹配] AI 匹配失败: {e}")
            return None
    
    async def handle_skill(
        self,
        task: str,
        classification: Dict,
        files: List[Dict] = None,
        conversation_history: List[Dict] = None
    ) -> Dict[str, Any]:
        skill_name = classification.get("specified_skill") or classification.get("skill_name")
        
        if not skill_name:
            available_skills = self.get_all_skills()
            if not available_skills:
                return {
                    "success": False,
                    "type": "skill",
                    "skills": [],
                    "response": "暂无技能，还没有办法完成这个任务。"
                }
            
            skill_name = await self.match_skill(task, available_skills)
            
            if not skill_name:
                skill_list = "\n".join([f"- {s.get('name')}: {s.get('description', '')}" for s in available_skills])
                return {
                    "success": False,
                    "type": "skill",
                    "skills": available_skills,
                    "response": f"我还没有能力完成这个任务。\n\n当前可用技能：\n{skill_list}"
                }
        
        logger.info(f"[技能执行] 技能名称: {skill_name}")
        logger.info(f"[技能执行] 任务: {task}")
        
        skill_result = await self.execute_skill(
            skill_name,
            task,
            files,
            conversation_history
        )
        
        logger.info(f"[技能执行] 结果: {json.dumps(skill_result, ensure_ascii=False)}")
        
        use_ai = skill_result.get("useai", True)
        
        if use_ai:
            analyzed_result = await self.analyze_skill_result(
                skill_name,
                task,
                skill_result
            )
            logger.info(f"[技能结果分析] {json.dumps(analyzed_result, ensure_ascii=False)}")
            
            if analyzed_result.get("success"):
                message = analyzed_result.get("message", "技能执行成功")
                result_files = analyzed_result.get("files", [])
                
                if result_files:
                    response_text = f"{message}\n\n文件：\n" + "\n".join([f"- {f}" for f in result_files])
                else:
                    response_text = f"{message}"
            else:
                response_text = f"技能执行失败：{analyzed_result.get('message', '未知错误')}"
            
            return {
                "success": analyzed_result.get("success", skill_result.get("success", False)),
                "type": "skill",
                "skill_name": skill_name,
                "result": skill_result,
                "analyzed": analyzed_result,
                "response": response_text,
                "files": analyzed_result.get("files", [])
            }
        else:
            logger.info(f"[技能结果] 不需要AI分析，直接返回结果")
            response_text = skill_result.get("output", "")
            result_files = skill_result.get("files", [])
            
            return {
                "success": skill_result.get("success", False),
                "type": "skill",
                "skill_name": skill_name,
                "result": skill_result,
                "response": response_text,
                "files": result_files
            }
    
    async def install_clawhub_skill(
        self,
        skill_url: str,
        timeout: int = 300
    ) -> Dict[str, Any]:
        try:
            logger.info(f"[ClawHub] 安装技能: {skill_url}")
            
            npx_cmd = find_executable("npx")
            logger.info(f"[ClawHub] npx路径: {npx_cmd}")
            
            if not npx_cmd:
                return {
                    "success": False,
                    "error": "未安装 Node.js 或 npx，请先安装 Node.js"
                }
            
            backend_dir = Path(__file__).parent
            
            cmd_str = f'"{npx_cmd}" -y clawhub@latest install {skill_url}'
            logger.info(f"[ClawHub] 执行命令: {cmd_str}")
            
            try:
                process = await asyncio.create_subprocess_shell(
                    cmd_str,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=str(backend_dir)
                )
                
                logger.info(f"[ClawHub] 进程已启动, PID: {process.pid}")
            except FileNotFoundError:
                return {
                    "success": False,
                    "error": "未安装 Node.js 或 npx，请先安装 Node.js"
                }
            
            try:
                logger.info(f"[ClawHub] 等待命令完成...")
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout
                )
                
                output = stdout.decode('utf-8', errors='ignore')
                error = stderr.decode('utf-8', errors='ignore')
                
                logger.info(f"[ClawHub] 命令完成, 返回码: {process.returncode}")
                logger.info(f"[ClawHub] stdout: {output[:500]}")
                if error:
                    logger.info(f"[ClawHub] stderr: {error[:500]}")
                
                success = process.returncode == 0
                
                if success:
                    skill_name = self._extract_skill_name(skill_url)
                    skill_path = self.skills_dir / skill_name
                    
                    if skill_path.exists():
                        await self._install_skill_dependencies(skill_path)
                        
                        # 检查是否有执行文件，如果没有则异步生成 main.py
                        main_file = skill_path / "main.py"
                        if not main_file.exists():
                            main_file = skill_path / "main.js"
                        if not main_file.exists():
                            skill_info = self.get_skill_info(skill_name)
                            if skill_info and skill_info.get("main"):
                                main_file = skill_path / skill_info["main"]
                        
                        if not main_file.exists():
                            logger.info(f"[ClawHub] 技能 {skill_name} 没有执行文件，异步生成 main.py")
                            asyncio.create_task(self._generate_skill_main_py(skill_path, skill_name))
                    
                    return {
                        "success": True,
                        "skill_name": skill_name,
                        "output": output,
                        "error": None
                    }
                else:
                    return {
                        "success": False,
                        "error": error or output
                    }
                    
            except asyncio.TimeoutError:
                process.kill()
                return {
                    "success": False,
                    "error": f"安装超时（{timeout}秒）"
                }
                
        except Exception as e:
            logger.error(f"[ClawHub] 安装异常: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def _install_skill_dependencies(self, skill_path: Path) -> Dict[str, Any]:
        try:
            skill_info_file = skill_path / "skill-info.json"
            if not skill_info_file.exists():
                skill_info_file = skill_path / "skill.json"
            
            if not skill_info_file.exists():
                return {"success": True, "message": "无依赖信息"}
            
            with open(skill_info_file, 'r', encoding='utf-8') as f:
                skill_info = json.load(f)
            
            install_config = skill_info.get("install", {})
            if not install_config:
                return {"success": True, "message": "无安装配置"}
            
            install_path = skill_path / install_config.get("path", ".")
            npm_install_cmd = install_config.get("command", "npm install")
            
            if not (install_path / "package.json").exists():
                return {"success": True, "message": "无 package.json"}
            
            node_cmd = find_executable("node")
            if not node_cmd:
                return {"success": False, "error": "未安装 Node.js"}
            
            cmd = f'cd "{install_path}" && npm install'
            logger.info(f"[技能依赖] 安装命令: {cmd}")
            
            process = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=300
            )
            
            output = stdout.decode('utf-8', errors='ignore')
            error = stderr.decode('utf-8', errors='ignore')
            
            if process.returncode == 0:
                logger.info(f"[技能依赖] 安装成功: {skill_path.name}")
                return {"success": True, "output": output}
            else:
                logger.error(f"[技能依赖] 安装失败: {error}")
                return {"success": False, "error": error}
                
        except Exception as e:
            logger.error(f"[技能依赖] 异常: {e}")
            return {"success": False, "error": str(e)}
    
    async def _generate_skill_main_py(self, skill_path: Path, skill_name: str) -> None:
        """
        异步生成技能的 main.py 执行文件
        
        根据 SKILL.md 中的描述，使用 AI 生成符合规范的 main.py
        """
        try:
            logger.info(f"[技能生成] 开始为 {skill_name} 生成 main.py")
            
            # 读取 SKILL.md 获取技能描述
            skill_md_file = skill_path / "SKILL.md"
            skill_description = ""
            skill_full_content = ""
            
            if skill_md_file.exists():
                try:
                    with open(skill_md_file, 'r', encoding='utf-8') as f:
                        skill_full_content = f.read()
                    
                    # 解析元数据
                    skill_info = self._parse_skill_md(skill_full_content)
                    if skill_info:
                        skill_description = skill_info.get('description', '')
                except Exception as e:
                    logger.error(f"[技能生成] 读取 SKILL.md 失败: {e}")
            
            # 如果没有描述，使用技能名
            if not skill_description:
                skill_description = f"{skill_name} 技能"
            
            # 导入 LLMClient
            from llm_client import LLMClient
            llm_client = LLMClient()
            
            # 构建生成 main.py 的 prompt
            prompt = f"""请根据以下技能描述，生成一个符合规范的 Python 技能执行文件 main.py。

技能名称: {skill_name}
技能描述: {skill_description}

SKILL.md 完整内容:
```markdown
{skill_full_content[:2000]}
```

请生成 main.py 文件内容，必须严格遵循以下规范:

1. 文件开头必须包含:
```python
import json
import sys
import os
from pathlib import Path
backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))
```

2. 必须定义 main(params: dict) -> dict 函数，参数和返回值必须符合规范

3. 返回值必须包含以下字段:
   - success: bool, 表示执行是否成功
   - output: str, 输出内容
   - files: list, 生成的文件列表
   - useai: bool, 是否需要 AI 分析结果
   - error: str or None, 错误信息

4. 如果 __name__ == '__main__' 部分必须能处理 stdin 输入的 JSON

5. 根据技能描述实现合理的功能逻辑，如果无法确定具体实现，可以返回提示信息说明技能需要手动配置

请直接返回完整的 main.py 文件内容，不要包含任何解释或 markdown 代码块标记。"""

            # 调用 AI 生成代码
            response = await llm_client.chat([
                {"role": "system", "content": "你是一个专业的 Python 开发者，专门生成符合规范的技能执行文件。"},
                {"role": "user", "content": prompt}
            ])
            
            generated_code = response.get("content", "")
            
            # 清理生成的代码（移除可能的 markdown 代码块标记）
            generated_code = generated_code.strip()
            if generated_code.startswith("```python"):
                generated_code = generated_code[9:]
            elif generated_code.startswith("```"):
                generated_code = generated_code[3:]
            if generated_code.endswith("```"):
                generated_code = generated_code[:-3]
            generated_code = generated_code.strip()
            
            # 确保代码包含必要的导入
            if "import json" not in generated_code:
                generated_code = "import json\n" + generated_code
            if "import sys" not in generated_code:
                generated_code = "import sys\n" + generated_code
            if "import os" not in generated_code:
                generated_code = "import os\n" + generated_code
            if "from pathlib import Path" not in generated_code:
                generated_code = "from pathlib import Path\n" + generated_code
            
            # 添加 backend_dir 路径设置（如果还没有）
            if "backend_dir = Path(__file__).resolve().parent.parent.parent" not in generated_code:
                backend_setup = """backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))

"""
                # 在导入语句后插入
                lines = generated_code.split('\n')
                import_idx = 0
                for i, line in enumerate(lines):
                    if line.startswith('import ') or line.startswith('from '):
                        import_idx = i + 1
                lines.insert(import_idx, backend_setup.strip())
                generated_code = '\n'.join(lines)
            
            # 写入 main.py 文件
            main_py_file = skill_path / "main.py"
            with open(main_py_file, 'w', encoding='utf-8') as f:
                f.write(generated_code)
            
            logger.info(f"[技能生成] 成功生成 main.py: {main_py_file}")
            
        except Exception as e:
            logger.error(f"[技能生成] 生成 main.py 失败: {e}")
    
    def _convert_task_to_js_args(self, task: str, skill_info: dict = None, params: dict = None) -> str:
        import os
        task = task.strip()
        
        if skill_info and params:
            main_path = skill_info.get("main", "")
            
            if "edge-tts" in main_path or "tts" in main_path:
                import tempfile
                temp_dir = tempfile.gettempdir()
                output_file = os.path.join(temp_dir, f"tts_output_{os.getpid()}.mp3")
                output_file = output_file.replace("\\", "/")
                
                args = [f'"{task}"']
                
                if params.get("voice"):
                    args.append(f'--voice {params["voice"]}')
                if params.get("rate"):
                    args.append(f'--rate {params["rate"]}')
                if params.get("pitch"):
                    args.append(f'--pitch {params["pitch"]}')
                if params.get("volume"):
                    args.append(f'--volume {params["volume"]}')
                
                args.append(f'--output "{output_file}"')
                
                return " ".join(args)
        
        return f'"{task}"'
    
    def _extract_skill_name(self, url_or_name: str) -> str:
        if '/' in url_or_name:
            parts = url_or_name.strip('/').split('/')
            return parts[-1]
        return url_or_name
    
    async def uninstall_skill(
        self,
        skill_name: str
    ) -> Dict[str, Any]:
        skill_path = self.skills_dir / skill_name
        if not skill_path.exists():
            return {
                "success": False,
                "error": f"技能 {skill_name} 不存在"
            }
        
        try:
            shutil.rmtree(skill_path)
            return {
                "success": True,
                "skill_name": skill_name
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    async def search_clawhub(
        self,
        query: str,
        timeout: int = 30
    ) -> Dict[str, Any]:
        try:
            npx_cmd = find_executable("npx")
            if not npx_cmd:
                return {
                    "success": False,
                    "error": "未安装 Node.js 或 npx"
                }
            
            cmd_str = f'"{npx_cmd}" clawhub@latest search {query}'
            
            process = await asyncio.create_subprocess_shell(
                cmd_str,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout
                )
                
                output = stdout.decode('utf-8', errors='ignore')
                
                if process.returncode == 0:
                    return {
                        "success": True,
                        "results": output
                    }
                else:
                    return {
                        "success": False,
                        "error": stderr.decode('utf-8', errors='ignore')
                    }
                    
            except asyncio.TimeoutError:
                process.kill()
                return {
                    "success": False,
                    "error": "搜索超时"
                }
                
        except FileNotFoundError:
            return {
                "success": False,
                "error": "未安装 Node.js 或 npx"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


agent_skills = AgentSkills()
