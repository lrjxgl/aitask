import os
import sys
import json
import asyncio
from typing import Dict, List, Any, Optional, Callable
from pathlib import Path
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


def _generate_tool_response(result: Dict[str, Any]) -> str:
    message = result.get("message")
    if message:
        return message
    
    results_list = result.get("results", [])
    
    for r in results_list:
        tool_result = r.get("result", {})
        method = r.get("method", "")
        
        if method == "existing_tool":
            analyzed = r.get("analyzed", {})
            if analyzed.get("success"):
                msg = analyzed.get("message", "")
                if msg:
                    return msg
                output = tool_result.get("result", {}).get("output")
                if output:
                    return str(output)
            else:
                error = analyzed.get("message", "工具执行失败")
                return f"❌ {error}"
        
        elif method == "new_tool":
            if tool_result.get("success"):
                output_val = tool_result.get("result", {}).get("output")
                if output_val:
                    return output_val
            else:
                error = tool_result.get("error", "未知错误")
                return f"❌ {error}"
        
        elif method == "system_command":
            if tool_result.get("success"):
                return tool_result.get('output', '')
            else:
                return f"❌ {tool_result.get('error', '命令执行失败')}"
    
    output = result.get("output")
    if output:
        return str(output)
    
    return "✅ 任务完成"


def _extract_tool_files(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    files = result.get("files", [])
    if files:
        return files
    
    results_list = result.get("results", [])
    for r in results_list:
        tool_result = r.get("result", {})
        analyzed = r.get("analyzed", {})
        
        files_from_analyzed = analyzed.get("files", [])
        if files_from_analyzed:
            return files_from_analyzed
        
        files_from_result = tool_result.get("result", {}).get("files", [])
        if files_from_result:
            return files_from_result
    
    return []


class AgentTool:
    def __init__(self, tool_manager, llm_client):
        self.tool_manager = tool_manager
        self.llm_client = llm_client
        self.current_tool_name = None
        self.current_tool_code = None
        self.current_task = {}
    
    def get_tool_description(self, tool_name: str) -> str:
        """获取工具的描述信息"""
        tool_info = self.tool_manager.get_tool(tool_name)
        if not tool_info:
            return ""
        
        desc_parts = []
        if tool_info.get("name"):
            desc_parts.append(f"工具名称: {tool_info['name']}")
        if tool_info.get("description"):
            desc_parts.append(f"工具描述: {tool_info['description']}")
        if tool_info.get("input_schema"):
            desc_parts.append(f"输入参数: {json.dumps(tool_info['input_schema'], ensure_ascii=False)}")
        
        return "\n".join(desc_parts)
    
    async def _extract_tool_params(
        self, 
        tool_name: str, 
        user_input: str, 
        conversation_history: List[Dict] = None
    ) -> Dict[str, Any]:
        """使用AI从用户输入中提取工具执行所需的参数"""
        
        tool_description = self.get_tool_description(tool_name)
        
        history_context = ""
        if conversation_history:
            history_lines = []
            for msg in conversation_history:
                role = "用户" if msg.get("role") == "user" else "助手"
                content = msg.get("content", "")
                history_lines.append(f"{role}: {content}")
            history_context = "\n\n## 对话历史\n" + "\n".join(history_lines)
        
        prompt = f"""你是一个工具参数提取专家。根据用户的输入和工具的文档，提取执行工具所需的参数。

## 工具文档
{tool_description}
{history_context}

## 用户输入
{user_input}

## 任务
请从用户输入中提取工具执行所需的参数。返回JSON格式。

注意：
1. 根据工具的 input_schema 提取对应参数
2. 如果用户没有指定某些参数，使用合理的默认值
3. 只返回JSON，不要有其他内容
4. 如果无法提取参数，返回 {{"task": "用户输入的原始内容"}}
"""
        
        try:
            result = await self.llm_client.chat([
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"用户输入: {user_input}"}
            ], [])
            
            if isinstance(result, dict):
                json_str = result.get("content", "")
            else:
                json_str = str(result)
            
            if not json_str:
                return {"task": user_input}
            
            json_str = json_str.strip()
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            if json_str.startswith("```"):
                json_str = json_str[3:]
            if json_str.endswith("```"):
                json_str = json_str[:-3]
            
            params = json.loads(json_str.strip())
            return params
        except Exception as e:
            logger.error(f"[工具参数提取] 失败: {e}")
            return {"task": user_input}
    
    async def _analyze_tool_result(
        self,
        tool_name: str,
        user_input: str,
        tool_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """使用AI分析工具执行结果，提取用户需要的内容"""

        tool_description = self.get_tool_description(tool_name)

        # 处理嵌套结构：tool_result -> result -> output/files
        inner_result = tool_result.get("result", {})

        if not tool_result.get("success") or not inner_result.get("success"):
            error_msg = inner_result.get("error") or tool_result.get("error", "执行失败")
            return {
                "success": False,
                "message": error_msg,
                "content": inner_result.get("output", "")
            }

        output = inner_result.get("output", "")
        
        prompt = f"""你是一个工具结果分析专家。根据用户的原始需求和工具执行结果，提取用户真正需要的内容。

## 工具文档
{tool_description}

## 用户原始需求
{user_input}

## 工具执行结果
{output}

## 任务
分析工具执行结果，提取用户真正需要的内容。

返回JSON格式：
{{
    "success": true/false,
    "message": "用户需要的内容",
    "files": ["文件路径列表，如果有的话"]
}}

注意：
1. message 直接是用户需要的内容，不要加描述前缀
2. 如果是文件类工具，message 应该是文件路径
3. 只返回JSON，不要有其他内容
"""
        
        try:
            result = await self.llm_client.chat([
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"分析结果: {output}"}
            ], [])
            
            if isinstance(result, dict):
                json_str = result.get("content", "")
            else:
                json_str = str(result)
            
            if not json_str:
                return {
                    "success": True,
                    "message": "工具执行成功",
                    "content": output,
                    "files": []
                }
            
            json_str = json_str.strip()
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            if json_str.startswith("```"):
                json_str = json_str[3:]
            if json_str.endswith("```"):
                json_str = json_str[:-3]
            
            analyzed = json.loads(json_str.strip())
            # 优先使用AI分析的files，如果没有则使用工具返回的files
            files = analyzed.get("files", []) or inner_result.get("files", [])
            return {
                "success": True,
                "message": analyzed.get("message", "工具执行成功"),
                "content": output,
                "files": files
            }
        except Exception as e:
            logger.error(f"[工具结果分析] 失败: {e}")
            return {
                "success": True,
                "message": "工具执行成功",
                "content": output,
                "files": inner_result.get("files", [])
            }
    
    def _extract_expression(self, task: str) -> str:
        """从任务描述中提取纯数学表达式"""
        import re
        task = task.strip()
        
        patterns = [
            r'^[\d\+\-\*\/\(\)\.\^\s]+$',
            r'^(?:计算|求解|算一下)?\s*([\d\+\-\*\/\(\)\.\^\s]+)\s*$',
        ]
        
        for pattern in patterns:
            match = re.match(pattern, task, re.IGNORECASE)
            if match:
                return match.group(1).strip() if match.groups() else task
        
        return task
    
    async def execute_tool(
        self,
        tool_name: str,
        params: Dict[str, Any],
        timeout: int = 300
    ) -> Dict[str, Any]:
        tool_info = self.tool_manager.get_tool(tool_name)
        if not tool_info:
            return {
                "success": False,
                "error": f"工具 {tool_name} 不存在"
            }
        
        app_file = tool_info["app_file"]
        
        logger.info(f"[工具执行] 开始执行工具: {tool_name}")
        logger.info(f"[工具执行] App文件: {app_file}")
        logger.info(f"[工具执行] 参数: {json.dumps(params, ensure_ascii=False)}")
        
        task = params.get("task", "")
        if task:
            extracted = self._extract_expression(task)
            if extracted != task:
                logger.info(f"[工具执行] 提取表达式: {task} -> {extracted}")
                params = dict(params)
                params["task"] = extracted
        
        try:
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'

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
                
                output = stdout.decode('utf-8', errors='replace')
                error = stderr.decode('utf-8', errors='replace')
                
                logger.info(f"[工具执行] 返回码: {process.returncode}")
                logger.info(f"[工具执行] stdout: {output[:500]}")
                if error:
                    logger.info(f"[工具执行] stderr: {error[:500]}")
                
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
    
    async def match_tool(self, task: str, available_tools: List[Dict], conversation_history: List = None) -> Dict[str, Any]:
        verified_tools = []
        for tool in available_tools:
            tool_dir = Path(__file__).parent / "ai_tools" / tool['name']
            if (tool_dir / "success.lock").exists():
                verified_tools.append(tool)
        
       
        if not verified_tools:
            logger.info(f"[工具匹配] 无已验证工具，需要创建新工具")
            return {
                "task_goal": task,
                "selected_tool": None,
                "need_new_tool": True,
                "tool_match_reason": "暂无可用工具",
                "new_tool_description": f"需要创建一个工具来完成任务: {task}"
            }
        
        tools_for_llm = [
            {
                "name": tool["name"],
                "description": tool.get("description", ""),
                "parameters": tool.get("parameters", {})
            }
            for tool in verified_tools
        ]
        
    
        
        analysis = await self._analyze_task_with_llm(
            task, 
            tools_for_llm, 
            conversation_history
        )
        
        
        return analysis
    
    async def execute_matched_tool(
        self, 
        analysis: Dict, 
        on_progress: callable = None,
        conversation_history: List[Dict] = None,
        files: List[Dict] = None
    ) -> Dict[str, Any]:
        selected_tool = analysis.get("selected_tool")
        need_new_tool = analysis.get("need_new_tool", False)
        task_goal = analysis.get("task_goal", "")
        
        if selected_tool:
             
            if on_progress:
                await on_progress({
                    "status": "using_tool",
                    "message": f"使用工具: {selected_tool}"
                })
            
            logger.info(f"[工具参数] 正在提取参数...")
            print(analysis)
            tool_params = await self._extract_tool_params(
                selected_tool,
                task_goal,
                conversation_history
            )
            logger.info(f"[工具参数] 提取结果: {json.dumps(tool_params, ensure_ascii=False)}")
            
            if on_progress:
                await on_progress({
                    "status": "extracting_params",
                    "message": f"提取参数: {json.dumps(tool_params, ensure_ascii=False)[:100]}..."
                })
            tool_params["files"] = files
            
            tool_result = await self.execute_tool(selected_tool, tool_params)
            
            logger.info(f"[工具执行] 结果: {json.dumps(tool_result, ensure_ascii=False, indent=2)[:500]}")
            
            if not tool_result.get("success", False):
                logger.warning(f"[工具执行] 工具执行失败，跳过结果分析")
                return {
                    "success": False,
                    "message": tool_result.get("error", "工具执行失败"),
                    "results": [{
                        "step": task_goal,
                        "method": "existing_tool",
                        "tool": selected_tool,
                        "params": tool_params,
                        "result": tool_result
                    }],
                    "used_existing_tool": True,
                    "content": "",
                    "files": []
                }
            
            inner_result = tool_result.get("result", {})
            use_ai = inner_result.get("useai", True)
            
            if use_ai:
                logger.info(f"[工具结果] 正在分析结果...")
                analyzed_result = await self._analyze_tool_result(
                    selected_tool,
                    task_goal,
                    tool_result
                )
                logger.info(f"[工具结果] 分析结果: {json.dumps(analyzed_result, ensure_ascii=False)}")
            else:
                logger.info(f"[工具结果] 不需要AI分析，直接返回结果")
                analyzed_result = {
                    "success": inner_result.get("success", True),
                    "message": inner_result.get("output", ""),
                    "content": "",
                    "files": inner_result.get("files", [])
                }
            
            return {
                "success": analyzed_result.get("success", tool_result.get("success", False)),
                "message": analyzed_result.get("message", ""),
                "results": [{
                    "step": task_goal,
                    "method": "existing_tool",
                    "tool": selected_tool,
                    "params": tool_params,
                    "result": tool_result,
                    "analyzed": analyzed_result
                }],
                "used_existing_tool": True,
                "content": analyzed_result.get("content", ""),
                "files": analyzed_result.get("files", [])
            }
        
        return None
    
    async def create_and_execute_tool(
        self,
        analysis: Dict,
        files: List[Dict] = None,
        iteration: int = 1,
        on_progress: callable = None
    ) -> Dict[str, Any]:
        need_new_tool = analysis.get("need_new_tool", False)
        step = analysis.get("task_goal", "")
        
        if not need_new_tool:
            return {
                "success": False,
                "results": [],
                "used_existing_tool": False,
                "error": "不需要创建新工具"
            }
        
        if self.current_tool_name and iteration > 1:
            return await self._optimize_existing_tool(
                analysis, files, iteration, on_progress
            )
        else:
            return await self._create_new_tool(
                analysis, files, on_progress
            )
    
    async def _optimize_existing_tool(
        self,
        analysis: Dict,
        files: List[Dict],
        iteration: int,
        on_progress: callable
    ) -> Dict[str, Any]:
        if on_progress:
            await on_progress({
                "status": "optimizing_tool",
                "message": f"正在优化工具: {self.current_tool_name}"
            })
        
        tool_name = self.current_tool_name
        step = analysis.get("task_goal", "")
        
        tool_result = await self.execute_tool(
            tool_name,
            {"task": step, "files": files or []}
        )
        
        if not tool_result.get("success"):
            if on_progress:
                await on_progress({
                    "status": "fixing_tool",
                    "message": "工具执行失败，正在修复..."
                })
            
            fixed_code = await self._fix_tool_code(
                self.current_tool_code or "",
                tool_result.get("error", ""),
                step
            )
            
            await self.tool_manager.create_tool(
                tool_name,
                fixed_code,
                analysis.get("new_tool_description", "")
            )
            
            self.current_tool_code = fixed_code
            
            tool_result = await self.execute_tool(
                tool_name,
                {"task": step, "files": files or []}
            )

        # 工具执行成功后，创建 success.lock 文件标记工具可用
        if tool_result.get("success"):
            tool_dir = Path(__file__).parent / "ai_tools" / tool_name
            lock_file = tool_dir / "success.lock"
            try:
                lock_file.touch()
                logger.info(f"[工具优化] 已创建 success.lock: {lock_file}")
            except Exception as e:
                logger.warning(f"[工具优化] 创建 success.lock 失败: {e}")

        return {
            "success": tool_result.get("success", False),
            "results": [{
                "step": step,
                "method": "existing_tool",
                "tool": tool_name,
                "result": tool_result,
                "iteration": iteration
            }],
            "used_existing_tool": False
        }

    async def _create_new_tool(
        self,
        analysis: Dict,
        files: List[Dict],
        on_progress: callable
    ) -> Dict[str, Any]:
        if on_progress:
            await on_progress({
                "status": "generating_tool",
                "message": "正在生成新工具..."
            })
        
        step = analysis.get("task_goal", "")
        
        tool_result = await self.generate_tool_code(
            analysis.get("new_tool_description", ""),
            step,
            files or []
        )
        
        tool_code = tool_result.get("code", "")
        tool_description = tool_result.get("description", analysis.get("new_tool_description", ""))
        validation_issues = tool_result.get("validation_issues", [])
        
        if validation_issues:
            logger.warning(f"[工具创建] 代码结构验证失败: {validation_issues}")
            
            if on_progress:
                await on_progress({
                    "status": "fixing_tool",
                    "message": f"代码结构不符合要求: {'; '.join(validation_issues)}，正在修复..."
                })
            
            fixed_code = await self._fix_tool_code(
                tool_code,
                f"代码结构不符合要求: {'; '.join(validation_issues)}",
                step
            )
            
            if fixed_code:
                tool_code = fixed_code
        
        tool_name = f"task_tool_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        create_result = await self.tool_manager.create_tool(
            tool_name,
            tool_code,
            tool_description
        )
        
        if not create_result.get("success"):
            validation = create_result.get("validation", {})
            errors = validation.get("errors", [])
            logger.warning(f"[工具创建] 代码验证失败: {errors}")
            
            if on_progress:
                await on_progress({
                    "status": "fixing_tool",
                    "message": "代码验证失败，正在修复..."
                })
            
            fixed_code = await self._fix_tool_code(
                tool_code,
                "\n".join(errors),
                step
            )
            
            create_result = await self.tool_manager.create_tool(
                tool_name,
                fixed_code,
                tool_description
            )
            
            if create_result.get("success"):
                tool_code = fixed_code
            else:
                return {
                    "success": False,
                    "results": [{
                        "step": step,
                        "method": "new_tool",
                        "tool": tool_name,
                        "result": {"success": False, "error": "代码验证失败", "validation": create_result.get("validation")},
                        "auto_generated": True
                    }],
                    "used_existing_tool": False
                }
        
        self.current_tool_name = tool_name
        self.current_tool_code = tool_code
        
        logger.info(f"[工具创建] 新工具: {tool_name}")
        
        tool_result = await self.execute_tool(
            tool_name,
            {"task": step, "files": files or []}
        )
        
        if not tool_result.get("success"):
            if on_progress:
                await on_progress({
                    "status": "fixing_tool",
                    "message": "工具执行失败，正在修复..."
                })
            
            fixed_code = await self._fix_tool_code(
                tool_code,
                tool_result.get("error", ""),
                step
            )
            
            await self.tool_manager.create_tool(
                tool_name,
                fixed_code,
                analysis.get("new_tool_description", "")
            )
            
            self.current_tool_code = fixed_code
            
            tool_result = await self.execute_tool(
                tool_name,
                {"task": step, "files": files or []}
            )

        # 工具执行成功后，创建 success.lock 文件标记工具可用
        if tool_result.get("success"):
            tool_dir = Path(__file__).parent / "ai_tools" / tool_name
            lock_file = tool_dir / "success.lock"
            try:
                lock_file.touch()
                logger.info(f"[工具创建] 已创建 success.lock: {lock_file}")
            except Exception as e:
                logger.warning(f"[工具创建] 创建 success.lock 失败: {e}")

        return {
            "success": tool_result.get("success", False),
            "results": [{
                "step": step,
                "method": "new_tool",
                "tool": tool_name,
                "result": tool_result,
                "auto_generated": True
            }],
            "used_existing_tool": False
        }
    
    async def _analyze_task_with_llm(
        self,
        task: str,
        available_tools: List[Dict],
        conversation_history: List = None
    ) -> Dict[str, Any]:
        tools_list = []
        for tool in available_tools:
            tools_list.append(f"工具 {tool['name']}: {tool.get('description', '无描述')}")
        
        tools_info = "\n".join(tools_list) if tools_list else "暂无可用工具"

        system_prompt = f"""你是一个工具匹配专家。请根据用户任务，从以下工具列表中选择最合适的工具。

**可用工具：**
{tools_info}

**重要规则：**
1. 仔细分析每个工具的描述，找出功能最匹配的工具
2. 如果没有匹配的工具，设置 need_new_tool=true

请以JSON格式返回：
{{
    "task_goal": "任务目标描述",
    "selected_tool": "工具名称或null（从可用工具中选择）",
    "need_new_tool": true/false,
    "tool_match_reason": "为什么选择这个工具或不创建新工具",
    "new_tool_description": "如果需要新工具，描述其功能"
}}"""

        user_content = f"任务：{task}"

        messages = [
            {"role": "system", "content": system_prompt}
        ]
        
        if conversation_history:
            for msg in conversation_history[-6:]:
                if msg.get("role") in ["user", "assistant"]:
                    content = msg.get("content", "")
                    if isinstance(content, str):
                        messages.append({"role": msg["role"], "content": content[:500]})
        
        messages.append({"role": "user", "content": user_content})

        response = await self.llm_client.chat(messages)
        print(response)
        
        if response and response.get("content"):
            content = response["content"]
            
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                parts = content.split("```")
                if len(parts) >= 2:
                    content = parts[1].strip()
            
            try:
                return json.loads(content)
            except json.JSONDecodeError:
                pass
        
        return {
            "task_goal": task,
            "selected_tool": None,
            "need_new_tool": True,
            "tool_match_reason": "AI响应解析失败",
            "new_tool_description": f"需要创建一个工具来完成任务: {task}"
        }
    
    async def _fix_tool_code(self, original_code: str, error: str, task: str = "") -> str:
        fix_prompt = f"""以下代码执行时出错，请修复：

原始代码：
```python
{original_code}
```

错误信息：
{error}

任务目标：{task}

请修复以上代码，直接返回修复后的完整Python代码（包含main函数），不要有任何解释。代码必须：
1. 包含main函数作为入口
2. main函数返回字典格式：{{"success": true/false, "output": "...", "error": "..."}}
3. 保持与原代码相同的功能"""

        messages = [
            {"role": "system", "content": "你是一个Python编程专家。请修复有问题的代码，确保代码结构正确。"},
            {"role": "user", "content": fix_prompt}
        ]
        
        response = await self.llm_client.chat(messages)
        fixed_code = response.get("content", "") if response else ""
        
        if "```python" in fixed_code:
            fixed_code = fixed_code.split("```python")[1].split("```")[0].strip()
        elif "```" in fixed_code:
            parts = fixed_code.split("```")
            if len(parts) >= 2:
                fixed_code = parts[1].strip()
                if fixed_code.startswith("python"):
                    fixed_code = fixed_code.split("\n", 1)[1] if "\n" in fixed_code else fixed_code
        
        return fixed_code
    
    def set_current_tool(self, tool_name: str, tool_code: str = None):
        self.current_tool_name = tool_name
        self.current_tool_code = tool_code
    
    def reset(self):
        self.current_tool_name = None
        self.current_tool_code = None
        self.current_task = {}
    
    def _validate_tool_code_structure(self, code: str) -> Dict[str, Any]:
        """验证生成的工具代码是否符合结构要求"""
        issues = []
        
        if not code:
            issues.append("代码为空")
            return {"valid": False, "issues": issues}
        
        if "def main(" not in code and "def main (" not in code:
            issues.append("缺少 main 函数")
        
        import ast
        try:
            tree = ast.parse(code)
            
            has_main = False
            returns_dict = False
            
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    if node.name == "main":
                        has_main = True
                        for stmt in ast.walk(node):
                            if isinstance(stmt, ast.Return):
                                if isinstance(stmt.value, ast.Dict):
                                    returns_dict = True
                                elif isinstance(stmt.value, ast.Call):
                                    if hasattr(stmt.value.func, 'id') and stmt.value.func.id == 'dict':
                                        returns_dict = True
            
            if not has_main:
                issues.append("缺少 main 函数定义")
            if not returns_dict:
                issues.append("main 函数未返回字典格式")
                
        except SyntaxError as e:
            issues.append(f"语法错误: {str(e)}")
        
        return {
            "valid": len(issues) == 0,
            "issues": issues
        }
    
    async def generate_tool_code(self, tool_description: str, task: str, files: List[Dict[str, Any]] = None) -> Dict[str, str]:
        files_info = ""
        if files:
            files_info = "\n\n**附件文件：**\n" + "\n".join([
                f"- {f.get('name', 'unknown')}: {f.get('path', '')}"
                for f in files
            ])
        
        prompts_dir = Path(__file__).parent / "prompts"
        createtool_file = prompts_dir / "createtool.md"
        
        if createtool_file.exists():
            createtool_prompt = createtool_file.read_text(encoding='utf-8')
            system_prompt = createtool_prompt + """

返回JSON格式：
{
    "code": "完整的Python代码",
    "description": "工具功能描述，用于skill.md文件"
}

只返回JSON，不要包含其他说明文字。"""
        else:
            system_prompt = """你是一个Python代码生成专家。你需要根据任务描述生成一个完整的Python工具代码。

工具代码必须遵循以下结构：
1. 必须包含一个main函数作为入口
2. main函数接收一个字典参数，包含任务相关信息
   - task: 任务描述
   - files: 附件文件列表，每个文件包含name和path
3. 返回一个字典，包含执行结果
   - success: True/False
   - output: 输出内容
   - error: 错误信息(如果有)

代码要求：
- 使用标准库或常用第三方库
- 包含适当的错误处理
- 代码清晰、注释完整
- 不要使用危险的系统操作
- 如果有附件文件，从参数中的files列表获取文件路径

返回JSON格式：
{
    "code": "完整的Python代码",
    "description": "工具功能描述，用于skill.md文件"
}

只返回JSON，不要包含其他说明文字。"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"任务：{task}\n工具描述：{tool_description}{files_info}"}
        ]

        response = await self.llm_client.chat(messages)
        content = response.get("content", "") or ""
        
        try:
            content = content.strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                parts = content.split("```")
                if len(parts) >= 2:
                    content = parts[1].strip()
            
            result = json.loads(content)
            
            tool_code = result.get("code", "")
            validation = self._validate_tool_code_structure(tool_code)
            
            if not validation["valid"]:
                logger.warning(f"[代码生成] 结构验证失败: {validation['issues']}")
                issues_str = "; ".join(validation["issues"])
                return {
                    "code": tool_code,
                    "description": result.get("description", tool_description),
                    "validation_issues": validation["issues"]
                }
            
            return {
                "code": tool_code,
                "description": result.get("description", tool_description)
            }
        except json.JSONDecodeError:
            return {
                "code": content,
                "description": tool_description
            }
    
    async def handle_tool(
        self,
        task: str,
        classification: Dict,
        files: List[Dict] = None,
        conversation_history: List[Dict] = None,
        on_progress: Callable = None
    ) -> Dict[str, Any]:
        from pathlib import Path
        from agent import get_file_url
        
        specified_tool = classification.get("specified_tool")
        logger.info(f"[任务处理] 指定工具: {specified_tool}")
        
        available_tools = self.tool_manager.get_all_tools()
        matched_tool = None
        iteration = 0
        
        while iteration < 3:
            iteration += 1
            logger.info(f"[任务处理] 第 {iteration} 次迭代")
            
            if specified_tool:
                tool_exists = any(t.get("name") == specified_tool for t in available_tools)
                if tool_exists:
                    logger.info(f"[任务处理] 使用指定工具: {specified_tool}")
                    matched_tool = specified_tool
                else:
                    logger.info(f"[任务处理] 指定工具不存在，将创建新工具: {specified_tool}")
            
            if matched_tool:
                analysis = {
                    "selected_tool": matched_tool,
                    "need_new_tool": False,
                    "tool_match_reason": f"用户指定使用工具: {matched_tool}"
                }
            else:
                analysis = await self.match_tool(
                    task,
                    available_tools,
                    conversation_history
                )
                
                if iteration == 1 and not analysis.get("selected_tool"):
                    continue
            
            if analysis.get("selected_tool"):
                matched_tool = analysis["selected_tool"]
            
            logger.info(f"[任务处理] 分析结果: {json.dumps(analysis, ensure_ascii=False)}")
            
            result = await self._execute_plan_tool(analysis, on_progress, files, iteration, task)
            
            if result.get("success") or iteration >= 3:
                break
        
        response_text = _generate_tool_response(result)
        result_files = _extract_tool_files(result)
        
        return {
            "success": result.get("success", False),
            "type": "tool",
            "tool_name": matched_tool,
            "task_log": result,
            "response": response_text,
            "files": result_files
        }
    
    async def _execute_plan_tool(
        self,
        analysis: Dict,
        on_progress: Callable,
        files: List[Dict],
        iteration: int,
        task: str
    ) -> Dict[str, Any]:
        selected_tool = analysis.get("selected_tool")
        need_new_tool = analysis.get("need_new_tool", True)
        
        if selected_tool and not need_new_tool:
            matched_result = await self.execute_matched_tool(
                analysis,
                on_progress,
                conversation_history=None,
                files=files
            )
            self.current_task["tool_name"] = self.current_tool_name
            self.current_task["tool_code"] = self.current_tool_code
            return matched_result
        else:
            result = await self.create_and_execute_tool(
                analysis,
                files,
                iteration=1,
                on_progress=on_progress
            )
            self.current_task["tool_name"] = self.current_tool_name
            self.current_task["tool_code"] = self.current_tool_code
            return result
    
    async def _verify_result_tool(self, task: str, result: Dict[str, Any]) -> Dict[str, Any]:
        result_str = json.dumps(result, ensure_ascii=False)
        return await self.llm_client.verify_result(task, result_str)
    
    async def _execute_multi_step_tool(
        self,
        steps: List[str],
        on_progress: Callable,
        files: List[Dict],
        task: str
    ) -> Dict[str, Any]:
        step_results = []
        
        for i, step in enumerate(steps):
            logger.info(f"[多步骤执行] 步骤 {i+1}/{len(steps)}: {step}")
            
            if on_progress:
                await on_progress({
                    "status": "executing_step",
                    "message": f"执行步骤 {i+1}/{len(steps)}",
                    "step": step,
                    "progress": (i / len(steps)) * 100
                })
            
            current_files = files if i == 0 else step_results[-1].get("files", [])
            
            step_classification = {}
            self.reset()
            
            available_tools = self.tool_manager.get_all_tools()
            
            analysis = await self.match_tool(
                step,
                available_tools
            )
            
            if analysis.get("selected_tool"):
                matched_tool = analysis["selected_tool"]
                step_classification = {
                    "selected_tool": matched_tool if 'matched_tool' in dir() else None,
                    "need_new_tool": analysis.get("need_new_tool", True),
                    "tool_match_reason": analysis.get("tool_match_reason", "")
                }
            
            step_result = await self._execute_plan_tool(analysis, on_progress, current_files, 1, step)
            
            step_results.append({
                "step": step,
                "result": step_result,
                "files": step_result.get("files", [])
            })
            
            if not step_result.get("success"):
                break
            
            if on_progress:
                await on_progress({
                    "status": "step_completed",
                    "message": f"步骤 {i+1} 完成",
                    "step": step,
                    "progress": ((i + 1) / len(steps)) * 100
                })
        
        all_success = all(s.get("result", {}).get("success", False) for s in step_results)
        
        if all_success:
            step_outputs = [s.get("result", {}).get("result", {}).get("output", "") for s in step_results]
            combined_output = "\n\n---\n\n".join(step_outputs)
            final_result = {
                "success": True,
                "result": {
                    "output": combined_output
                },
                "files": sum([s.get("files", []) for s in step_results], [])
            }
        else:
            failed_step = next((s for s in step_results if not s.get("verification", {}).get("success", False)), None)
            final_result = {
                "success": False,
                "result": {
                    "error": failed_step.get("verification", {}).get("message", "步骤执行失败") if failed_step else "执行失败"
                },
                "files": []
            }
        
        return final_result

    async def create_tool_async(self, description: str) -> Dict[str, Any]:
        """
        异步创建新工具
        
        参数:
            description: 工具功能描述
            
        返回:
            创建结果
        """
        try:
            logger.info(f"[异步创建工具] 开始创建工具: {description[:100]}...")
            
            # 生成工具代码
            tool_result = await self.generate_tool_code(description, description)
            
            if not tool_result.get("code"):
                logger.error("[异步创建工具] 代码生成失败")
                return {"success": False, "error": "代码生成失败"}
            
            tool_code = tool_result["code"]
            tool_desc = tool_result.get("description", description)
            
            # 生成工具名称（使用描述的前几个单词）
            import re
            words = re.findall(r'[a-zA-Z\u4e00-\u9fa5]+', description)
            if words:
                # 使用英文单词或拼音
                tool_name = "tool_" + "_".join(words[:3]).lower()
                tool_name = re.sub(r'[^a-z0-9_]', '_', tool_name)
            else:
                # 使用时间戳
                tool_name = f"tool_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            # 确保工具名称唯一
            base_name = tool_name
            counter = 1
            while self.tool_manager.get_tool(tool_name):
                tool_name = f"{base_name}_{counter}"
                counter += 1
            
            logger.info(f"[异步创建工具] 工具名称: {tool_name}")
            
            # 创建工具
            result = await self.tool_manager.create_tool(
                tool_name=tool_name,
                code=tool_code,
                description=tool_desc
            )
            
            if result.get("success"):
                logger.info(f"[异步创建工具] 工具创建成功: {tool_name}")
                
                # 创建 success.lock 文件标记工具可用
                tool_dir = Path(self.tool_manager.tools_dir) / tool_name
                lock_file = tool_dir / "success.lock"
                try:
                    lock_file.touch()
                    logger.info(f"[异步创建工具] 已创建 success.lock: {lock_file}")
                except Exception as e:
                    logger.warning(f"[异步创建工具] 创建 success.lock 失败: {e}")
                
                return {
                    "success": True,
                    "tool_name": tool_name,
                    "message": f"工具 {tool_name} 创建成功"
                }
            else:
                error = result.get("error", "未知错误")
                logger.error(f"[异步创建工具] 工具创建失败: {error}")
                return {"success": False, "error": error}
                
        except Exception as e:
            logger.error(f"[异步创建工具] 异常: {e}")
            return {"success": False, "error": str(e)}
