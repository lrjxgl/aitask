import os
import json
import subprocess
import asyncio
from typing import Dict, List, Any, Optional
from pathlib import Path
import shutil
import ast
import py_compile
import sys
import logging

logger = logging.getLogger(__name__)


def load_clipath_env() -> Dict[str, str]:
    """
    加载 clipath.cfg 中的环境变量
    
    返回:
        环境变量字典
    """
    env_vars = {}
    clipath_file = Path(__file__).parent / "clipath.cfg"
    
    if clipath_file.exists():
        try:
            with open(clipath_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and '=' in line:
                        key, value = line.split('=', 1)
                        env_vars[key.strip()] = value.strip()
            logger.info(f"[环境变量] 从 clipath.cfg 加载了 {len(env_vars)} 个环境变量")
        except Exception as e:
            logger.error(f"[环境变量] 加载 clipath.cfg 失败: {e}")
    
    return env_vars


def get_env_with_clipath() -> Dict[str, str]:
    """
    获取包含 clipath.cfg 环境变量的完整环境变量字典
    
    返回:
        合并后的环境变量字典
    """
    env = os.environ.copy()
    env['PYTHONIOENCODING'] = 'utf-8'
    clipath_env = load_clipath_env()
    env.update(clipath_env)
    return env


class ToolManager:
    def __init__(self, tools_dir: str = None):
        if tools_dir is None:
            self.tools_dir = Path(__file__).parent / "ai_tools"
        else:
            self.tools_dir = Path(tools_dir)
            
        self.tools_cache: Dict[str, Dict[str, Any]] = {}
        self.system_commands: List[str] = []
        self.installed_software: List[str] = []
        
    async def initialize(self):
        self.tools_dir.mkdir(parents=True, exist_ok=True)
        await self.scan_tools()
        await self.scan_system_commands()
        await self.scan_installed_software()
    
    async def scan_tools(self):
        self.tools_cache.clear()
        
        if not self.tools_dir.exists():
            return
        
        for tool_dir in self.tools_dir.iterdir():
            if tool_dir.is_dir():
                tool_info = self._load_tool_info(tool_dir)
                if tool_info:
                    self.tools_cache[tool_dir.name] = tool_info
    
    def _load_tool_info(self, tool_dir: Path) -> Optional[Dict[str, Any]]:
        config_file = tool_dir / "config.json"
        skill_file = tool_dir / "skill.md"
        app_file = tool_dir / "app.py"
        
        if not app_file.exists():
            return None
        
        tool_info = {
            "name": tool_dir.name,
            "path": str(tool_dir),
            "app_file": str(app_file),
            "config": {},
            "description": "",
            "parameters": {}
        }
        
        if config_file.exists():
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    tool_info["config"] = json.load(f)
                    tool_info["parameters"] = tool_info["config"].get("parameters", {})
            except Exception:
                pass
        
        if skill_file.exists():
            try:
                with open(skill_file, 'r', encoding='utf-8') as f:
                    skill_content = f.read()
                    lines = skill_content.strip().split('\n')
                    if lines and lines[0].startswith('# '):
                        desc_lines = []
                        for line in lines[1:]:
                            line = line.strip()
                            if line.startswith('#'):
                                continue
                            if line:
                                desc_lines.append(line)
                        tool_info["description"] = ' '.join(desc_lines).strip()
            except Exception:
                pass
        
        return tool_info
    
    async def scan_system_commands(self):
        try:
            if os.name == 'nt':
                result = subprocess.run(
                    ["where", "python"],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
            else:
                result = subprocess.run(
                    ["which", "python"],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
            
            common_commands = [
                "python", "pip", "git", "npm", "node", "curl", "wget",
                "ls", "dir", "copy", "move", "del", "rm", "mkdir", "rmdir"
            ]
            self.system_commands = common_commands
        except Exception:
            self.system_commands = []
    
    async def scan_installed_software(self):
        self.installed_software = []
        
        if os.name == 'nt':
            program_files = [
                os.environ.get("ProgramFiles", "C:\\Program Files"),
                os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")
            ]
            
            for pf in program_files:
                if os.path.exists(pf):
                    try:
                        for item in os.listdir(pf):
                            if os.path.isdir(os.path.join(pf, item)):
                                self.installed_software.append(item)
                    except Exception:
                        pass
    
    def get_all_tools(self) -> List[Dict[str, Any]]:
        tools = []
        for tool_name, tool_info in self.tools_cache.items():
            tool_dir = self.tools_dir / tool_name
            is_available = (tool_dir / "success.lock").exists()
            tool_info_copy = tool_info.copy()
            tool_info_copy["available"] = is_available
            tools.append(tool_info_copy)
        return tools
    
    def get_tool(self, tool_name: str) -> Optional[Dict[str, Any]]:
        tool = self.tools_cache.get(tool_name)
        if tool:
            tool_dir = self.tools_dir / tool_name
            is_available = (tool_dir / "success.lock").exists()
            tool_copy = tool.copy()
            tool_copy["available"] = is_available
            return tool_copy
        return None
    
    def validate_python_code(self, code: str) -> Dict[str, Any]:
        errors = []
        warnings = []
        
        try:
            ast.parse(code)
        except SyntaxError as e:
            errors.append(f"语法错误 (行 {e.lineno}): {e.msg}")
            return {
                "valid": False,
                "errors": errors,
                "warnings": warnings
            }
        
        try:
            compile(code, '<string>', 'exec')
        except Exception as e:
            errors.append(f"编译错误: {str(e)}")
            return {
                "valid": False,
                "errors": errors,
                "warnings": warnings
            }
        
        tree = ast.parse(code)
        has_main = False
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == 'main':
                has_main = True
                break
        
        if not has_main:
            warnings.append("代码缺少 main 函数入口")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }

    def clean_code_block(self, code: str) -> str:
        code = code.strip()
        
        if code.startswith("```"):
            lines = code.split('\n')
            if lines[0].startswith("```"):
                lines[0] = ""
            if lines[-1].strip() == "```":
                lines[-1] = ""
            code = '\n'.join(lines).strip()
        
        if code.startswith("```python"):
            code = code[9:]
        elif code.startswith("```"):
            code = code[3:]
        
        if code.endswith("```"):
            code = code[:-3]
        
        return code.strip()

    async def create_tool(
        self,
        tool_name: str,
        code: str,
        description: str = "",
        config: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        code = self.clean_code_block(code)
        
        validation = self.validate_python_code(code)
        if not validation["valid"]:
            return {
                "success": False,
                "error": "代码验证失败",
                "validation": validation
            }
        
        if validation["warnings"]:
            print(f"[工具创建] 警告: {validation['warnings']}")
        
        tool_dir = self.tools_dir / tool_name
        tool_dir.mkdir(parents=True, exist_ok=True)
        
        app_file = tool_dir / "app.py"
        with open(app_file, 'w', encoding='utf-8') as f:
            f.write(code)
        
        skill_file = tool_dir / "skill.md"
        skill_content = f"# {tool_name}\n\n{description}"
        with open(skill_file, 'w', encoding='utf-8') as f:
            f.write(skill_content)
        
        config_file = tool_dir / "config.json"
        tool_config = config or {}
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(tool_config, f, indent=2, ensure_ascii=False)
        
        await self.scan_tools()
        
        return {
            "success": True,
            "tool": self.tools_cache.get(tool_name),
            "validation": validation
        }
    
    async def execute_tool(
        self,
        tool_name: str,
        params: Dict[str, Any],
        timeout: int = 300
    ) -> Dict[str, Any]:
        tool_info = self.get_tool(tool_name)
        if not tool_info:
            return {
                "success": False,
                "error": f"工具 {tool_name} 不存在"
            }
        
        app_file = tool_info["app_file"]

        try:
            # 获取包含 clipath.cfg 的环境变量
            env = get_env_with_clipath()

            process = await asyncio.create_subprocess_exec(
                sys.executable,
                app_file,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                stdin=asyncio.subprocess.PIPE,
                env=env
            )

            input_data = json.dumps(params, ensure_ascii=False).encode('utf-8')
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(input=input_data),
                    timeout=timeout
                )
                
                output = stdout.decode('utf-8', errors='ignore')
                error = stderr.decode('utf-8', errors='ignore')
                
                if process.returncode == 0:
                    try:
                        result = json.loads(output)
                        return {
                            "success": True,
                            "result": result
                        }
                    except json.JSONDecodeError:
                        return {
                            "success": True,
                            "result": {"output": output}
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
                    "error": f"工具执行超时（{timeout}秒）"
                }
                
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    async def install_pip_package(
        self,
        package_name: str,
        timeout: int = 300
    ) -> Dict[str, Any]:
        from agent_pip import agent_pip
        return await agent_pip.install_package(package_name, timeout)
    
    async def uninstall_pip_package(
        self,
        package_name: str,
        timeout: int = 300
    ) -> Dict[str, Any]:
        from agent_pip import agent_pip
        return await agent_pip.uninstall_package(package_name, timeout)
    
    def update_tool_config(
        self,
        tool_name: str,
        config: Dict[str, Any]
    ) -> bool:
        tool_info = self.get_tool(tool_name)
        if not tool_info:
            return False
        
        config_file = Path(tool_info["path"]) / "config.json"
        
        try:
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            return True
        except Exception:
            return False

    async def execute_system_command(
        self,
        command: str,
        timeout: int = 60
    ) -> Dict[str, Any]:
        try:
            # 确保输出目录存在
            outputs_dir = Path(__file__).parent / "outputs"
            outputs_dir.mkdir(parents=True, exist_ok=True)

            # 获取包含 clipath.cfg 的环境变量
            env = get_env_with_clipath()

            if os.name == 'nt':
                process = await asyncio.create_subprocess_shell(
                    command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    shell=True,
                    cwd=str(outputs_dir),
                    env=env
                )
            else:
                process = await asyncio.create_subprocess_shell(
                    command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=str(outputs_dir),
                    env=env
                )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout
                )
                
                output = stdout.decode('utf-8', errors='ignore')
                error = stderr.decode('utf-8', errors='ignore')
                
                return {
                    "success": process.returncode == 0,
                    "output": output,
                    "error": error if error else None,
                    "return_code": process.returncode
                }
                
            except asyncio.TimeoutError:
                process.kill()
                return {
                    "success": False,
                    "error": f"命令执行超时（{timeout}秒）"
                }
                
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    def check_software_installed(self, software_name: str) -> Dict[str, Any]:
        software_lower = software_name.lower()
        
        for sw in self.installed_software:
            if software_lower in sw.lower():
                return {
                    "installed": True,
                    "name": sw,
                    "path": None
                }
        
        common_software = {
            "python": ["python", "python3"],
            "node": ["node", "nodejs"],
            "npm": ["npm"],
            "git": ["git"],
            "vscode": ["code", "vscode", "visual studio code"],
            "chrome": ["chrome", "google chrome"],
            "firefox": ["firefox"],
        }
        
        if software_lower in common_software:
            for cmd in common_software[software_lower]:
                if shutil.which(cmd):
                    return {
                        "installed": True,
                        "name": software_name,
                        "path": shutil.which(cmd)
                    }
        
        if shutil.which(software_lower):
            return {
                "installed": True,
                "name": software_name,
                "path": shutil.which(software_lower)
            }
        
        return {
            "installed": False,
            "name": software_name,
            "path": None
        }

    def get_system_info(self) -> Dict[str, Any]:
        return {
            "os": os.name,
            "system_commands": self.system_commands,
            "installed_software": self.installed_software[:50]
        }
    
    async def delete_tool(self, tool_name: str) -> Dict[str, Any]:
        tool_dir = self.tools_dir / tool_name
        
        import os
        print(f"[删除工具] 尝试删除: {tool_name}")
        print(f"[删除工具] 工具目录: {tool_dir}")
        print(f"[删除工具] 目录存在: {tool_dir.exists()}")
        
        if not tool_dir.exists():
            print(f"[删除工具] 工具不存在")
            return {"success": False, "error": "工具不存在"}
        
        try:
            import shutil
            shutil.rmtree(tool_dir)
            
            if tool_name in self.tools_cache:
                del self.tools_cache[tool_name]
            
            print(f"[删除工具] 成功删除: {tool_name}")
            return {"success": True, "message": f"工具 {tool_name} 已删除"}
        except Exception as e:
            print(f"[删除工具] 删除失败: {str(e)}")
            return {"success": False, "error": str(e)}
