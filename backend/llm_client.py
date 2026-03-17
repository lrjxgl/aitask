from openai import AsyncOpenAI
from config import get_settings
from typing import List, Dict, Any, Optional
from pathlib import Path
import json


class LLMClient:
    def __init__(self):
        settings = get_settings()
        self.client = AsyncOpenAI(
            api_key=settings.AI_API_KEY,
            base_url=settings.AI_BASE_URL
        )
        self.model = settings.AI_MODEL
        self.max_tokens = settings.AI_MAX_TOKENS
        self.temperature = settings.AI_TEMPERATURE

    async def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        tool_choice: str = "auto"
    ) -> Dict[str, Any]:
        kwargs = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature
        }
        
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = tool_choice
        
        response = await self.client.chat.completions.create(**kwargs)
       
        result = {
            "content": response.choices[0].message.content,
            "role": response.choices[0].message.role
        }
        
        if response.choices[0].message.tool_calls:
            result["tool_calls"] = [
                {
                    "id": tc.id,
                    "name": tc.function.name,
                    "arguments": json.loads(tc.function.arguments)
                }
                for tc in response.choices[0].message.tool_calls
            ]
        
        return result

    async def classify_input(self, user_input: str, system_info: Dict[str, Any] = None, ai_commands: List[Dict[str, Any]] = None, conversation_history: List[Dict[str, Any]] = None, available_skills: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        user_lower = user_input.lower()
        
        tool_name_match = None
        tool_patterns = [
            r'@工具[:：]\s*(task_tool_\w+)',
            r'@tool[:：]\s*(task_tool_\w+)',
            r'使用\s+(task_tool_\w+)',
            r'用\s+(task_tool_\w+)'
        ]
        
        skill_name_match = None
        skill_patterns = [
            r'@技能[:：]\s*(\w+)',
            r'@skill[:：]\s*(\w+)'
        ]
        
        import re
        for pattern in tool_patterns:
            match = re.search(pattern, user_input, re.IGNORECASE)
            if match:
                tool_name_match = match.group(1)
                break
        
        for pattern in skill_patterns:
            match = re.search(pattern, user_input, re.IGNORECASE)
            if match:
                skill_name_match = match.group(1)
                break
        
        if "@命令" in user_input or "@command" in user_lower:
            return {"type": "command", "reason": "用户使用@命令标记明确指定使用命令", "command": None, "specified_tool": tool_name_match}
        
        if "@技能" in user_input or "@skill" in user_lower or skill_name_match:
            return {"type": "skill", "reason": "用户使用@技能标记明确指定使用技能", "command": None, "specified_skill": skill_name_match}
        
        if "@聊天" in user_input or "@chat" in user_lower:
            return {"type": "chat", "reason": "用户使用@聊天标记明确指定聊天模式", "command": None, "specified_tool": tool_name_match}
        
        if "@工具" in user_input or "@tool" in user_lower or tool_name_match:
            return {"type": "tool", "reason": "用户使用@工具标记明确指定使用工具", "command": None, "specified_tool": tool_name_match}
        

        
        ai_commands_str = ""
        if ai_commands:
            available_cmds = [cmd for cmd in ai_commands if cmd.get("available")]
            if available_cmds:
                ai_commands_str = "\n\n**可用预定义命令：**\n" + "\n".join([
                    f"- {cmd['name']}: {cmd.get('description', '')[:50]}"
                    for cmd in available_cmds[:10]
                ])
        
        skills_str = ""
        if available_skills:
            skills_str = "\n\n**可用技能：**\n" + "\n".join([
                f"- {skill.get('name')}: {skill.get('description', '')[:80]}"
                for skill in available_skills[:15]
            ])
        
        system_prompt = f"""你是一个任务分类专家。请根据用户意图判断应该如何处理。

**核心判断原则（按优先级）：**

1. 优先检查是否有匹配的技能可用！
   - 用户的需求是否与某个技能的功能匹配？
   - 技能名称、关键词、描述是否与用户需求相关？
   - 如果有匹配的技能，优先使用技能 (type: skill)

2. 用户是否明确要求使用命令？
   - 关键词：用命令、使用命令、执行命令、命令查询、命令行等
   - 如果用户明确要求使用命令，选择 command

3. 用户是否明确要求使用工具？
   - 关键词：用工具、使用工具、工具处理等
   - 如果用户明确要求使用工具，选择 tool

4. 用户是否要求"执行某个动作"？
   - 关键词：转换、处理、生成、创建、修改、删除、下载、上传、分析等
   - 如果有这些动词，说明用户想要执行操作，不是聊天

5. 是否有附件文件需要处理？
   - 如果用户上传了文件，通常需要处理文件
   - 图片、文档、数据文件等都需要工具处理

6. 用户意图分类：
   - chat: 用户只是想聊天、问问题、获取信息
   - skill: 有匹配的技能可用
   - command: 用户想执行简单的系统命令（查看目录、检查软件等）
   - tool: 用户想执行复杂操作（文件处理、数据转换、图片处理等），且没有匹配的技能
{skills_str}
{ai_commands_str}
**重要规则：**
- 优先检查技能是否匹配用户需求！
- 用户明确说"用命令"时 → command
- 用户明确说"用工具"时 → tool
- 用户说"用工具或命令"时，根据任务性质判断
- "你好"、"什么是Python" → chat
- "当前目录"、"检查Python是否安装" → command  
- "转换图片格式"、"处理这个文件"、"分析数据" → tool (如果没有匹配技能)
- 有附件文件 + 任何操作请求 → tool (如果没有匹配技能)

请以JSON格式返回：
{{
    "type": "chat 或 skill 或 command 或 tool",
    "reason": "简述判断理由",
    "command": "如果是command，提供具体命令，否则null",
    "command_description": "命令用途说明",
    "skill_name": "如果有匹配的技能，提供技能名称，否则null"
}}"""

        os_type = "Windows" if system_info and system_info.get('os') == 'nt' else "Linux/Mac"
        
        messages = [
            {"role": "system", "content": system_prompt}
        ]
        
        if conversation_history:
            for msg in conversation_history[-6:]:
                if msg.get("role") in ["user", "assistant"]:
                    content = msg.get("content", "")
                    if isinstance(content, str):
                        messages.append({"role": msg["role"], "content": content})
        
        messages.append({"role": "user", "content": f"系统: {os_type}\n用户输入：{user_input}"})

        response = await self.chat(messages)
        
        try:
            if response["content"]:
                result = json.loads(response["content"])
                return result
        except json.JSONDecodeError:
            pass
        
        user_lower = user_input.lower()
        
        command_keywords = ["用命令", "使用命令", "执行命令", "命令查询", "命令行", "命令来"]
        tool_keywords = ["用工具", "使用工具", "工具处理", "工具来"]
        
        if any(kw in user_lower for kw in command_keywords):
            return {"type": "command", "reason": "用户明确要求使用命令", "command": None}
        
        if any(kw in user_lower for kw in tool_keywords):
            return {"type": "tool", "reason": "用户明确要求使用工具", "command": None}
        
        if available_skills:
            for skill in available_skills:
                skill_name = skill.get('name', '').lower()
                skill_keywords = skill.get('keywords', [])
                if isinstance(skill_keywords, str):
                    skill_keywords = [skill_keywords]
                skill_desc = skill.get('description', '').lower()
                
                task_lower = user_lower
                if skill_name in task_lower:
                    return {"type": "skill", "reason": f"匹配技能 {skill.get('name')}", "skill_name": skill.get('name')}
                
                for kw in skill_keywords:
                    if kw.lower() in task_lower:
                        return {"type": "skill", "reason": f"匹配技能关键词 {kw}", "skill_name": skill.get('name')}
                
                if skill_desc and len(skill_desc) > 10:
                    for kw in skill_keywords:
                        if kw.lower() in skill_desc and kw.lower() in task_lower:
                            return {"type": "skill", "reason": f"匹配技能描述 {skill.get('name')}", "skill_name": skill.get('name')}
        
        if "附件文件" in user_input or "转换" in user_input or "处理" in user_input:
            return {"type": "tool", "reason": "检测到需要处理的操作", "command": None}
        
        return {"type": "chat", "reason": "默认作为聊天处理", "command": None}

    async def generate_command(
        self, 
        user_input: str, 
        system_info: Dict[str, Any] = None, 
        ai_commands: List[Dict[str, Any]] = None,
        files: List[Dict[str, Any]] = None,
        conversation_history: List[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        ai_commands_str = ""
        if ai_commands:
            available_cmds = [cmd for cmd in ai_commands if cmd.get("available")]
            if available_cmds:
                ai_commands_str = "\n\n**可用预定义命令：**\n" + "\n".join([
                    f"- {cmd['name']}: {cmd.get('description', '')[:50]}"
                    for cmd in available_cmds[:10]
                ])
        
        files_str = ""
        if files:
            files_str = "\n\n**附件文件：**\n" + "\n".join([
                f"- {f.get('name', 'unknown')}: {f.get('path', '')}"
                for f in files
            ])
        
        os_type = "Windows" if system_info and system_info.get('os') == 'nt' else "Linux/Mac"
        
        output_dir = ""
        if files:
            from pathlib import Path
            outputs_path = Path(__file__).parent / "outputs"
            outputs_path.mkdir(parents=True, exist_ok=True)
            output_dir = str(outputs_path)
        
        output_dir_str = ""
        if output_dir:
            output_dir_str = f"\n\n**输出目录：** {output_dir} (生成的文件请保存到此目录)"
        
        system_prompt = f"""你是一个命令行专家。根据用户的实际需求生成准确的系统命令。

**系统环境：** {os_type}
{ai_commands_str}
{files_str}
{output_dir_str}

**重要规则：**
1. 必须根据用户的具体需求生成命令，不要生成无关命令
2. 用户指定使用某个工具时，必须使用该工具
3. 有附件文件时，命令中必须使用文件的实际路径
4. 输出文件必须保存到指定的输出目录
5. 如果命令会生成输出文件，必须在output_files中明确列出文件名
6. 只返回JSON，不要任何解释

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

        response = await self.chat(messages)
        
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

    async def simple_chat(self, user_input: str, conversation_history: List[Dict[str, Any]] = None) -> str:
        system_prompt = """你是一个友好、专业的AI助手。请用简洁、自然的方式回应用户。

回复要求：
- 对于问候，友好回应
- 对于问题，给出简洁有用的回答
- 保持对话自然流畅"""

        messages = [{"role": "system", "content": system_prompt}]
        
        if conversation_history:
            for msg in conversation_history[-6:]:
                if msg.get("role") in ["user", "assistant"]:
                    content = msg.get("content", "")
                    if isinstance(content, str):
                        messages.append({"role": msg["role"], "content": content})
        
        messages.append({"role": "user", "content": user_input})

        response = await self.chat(messages)
        return response["content"] or "抱歉，我暂时无法回应。"

    async def analyze_task(
        self, 
        task: str, 
        available_tools: List[Dict[str, Any]], 
        system_info: Dict[str, Any] = None,
        existing_tool_info: str = "",
        iteration: int = 1,
        conversation_history: List[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        iteration_hint = ""
        if iteration > 1:
            iteration_hint = f"""

**重要：这是第{iteration}次迭代**
- 已有工具需要优化完善，不要创建新工具
- 根据之前的执行结果改进工具代码
- 确保工具能够正确完成任务目标"""

        tools_list = []
        for tool in available_tools:
            tool_dir = Path(__file__).parent / "ai_tools" / tool['name']
            is_verified = (tool_dir / "success.lock").exists()
            prefix = "✓ " if is_verified else ""
            tools_list.append(f"{prefix}工具 {tool['name']}: {tool.get('description', '无描述')}")
        
        tools_info = "\n".join(tools_list) if tools_list else "暂无可用工具"

        system_prompt = f"""你是一个工具匹配专家。请根据用户任务，从以下工具列表中选择最合适的工具。

**可用工具：**
{tools_info}

**重要规则：**
1. 仔细分析每个工具的描述，找出功能最匹配的工具
2. 优先选择已验证通过的工具（带✓标记）
3. 如果没有匹配的工具，设置 need_new_tool=true 并描述需要什么功能的新工具
4. 如果任务包含多个步骤（用"然后"、"接着"、"再"、"之后"等连接），需要拆分成多个单步骤任务{iteration_hint}

**多步骤任务处理：**
- 识别任务中的连续动作，如"旋转图片→加文字→转视频"
- 将复杂任务拆分为步骤数组
- 每个步骤应该是独立的可执行任务
- 步骤之间有依赖关系，前一步骤的输出可能是后一步骤的输入

请以JSON格式返回：
{{
    "task_goal": "任务目标描述",
    "selected_tool": "工具名称或null（从可用工具中选择）",
    "need_new_tool": true/false,
    "tool_match_reason": "为什么选择这个工具或不创建新工具",
    "new_tool_description": "如果需要新工具，描述其功能",
    "multi_step": true/false,
    "steps": ["步骤1描述", "步骤2描述", ...]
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

        response = await self.chat(messages)
        print(f"[analyze_task] 原始响应: {response}")
        try:
            if response["content"]:
                return json.loads(response["content"])
        except json.JSONDecodeError:
            return {
                "task_goal": task,
                "task_type": "unknown",
                "complexity": "medium",
                "execution_method": "new_tool",
                "system_command": None,
                "selected_tool": None,
                "need_new_tool": True,
                "new_tool_description": "需要创建新工具来完成此任务",
                "execution_plan": [task]
            }

    async def verify_result(self, task: str, result: str) -> Dict[str, Any]:
        try:
            result_data = json.loads(result)
            if isinstance(result_data, dict):
                inner_result = result_data
                if result_data.get("result"):
                    inner_result = result_data.get("result")
                
                if inner_result.get("success") == True and inner_result.get("output"):
                    logger.info(f"[验证] 任务成功完成，output: {str(inner_result.get('output'))[:100]}")
                    return {
                        "success": True,
                        "completion_rate": 100,
                        "issues": [],
                        "suggestions": []
                    }
        except Exception as e:
            logger.error(f"[验证] 解析结果失败: {e}")
        
        system_prompt = """你是一个结果验证专家。请验证执行结果是否满足任务目标。

重要规则：
1. 首先检查执行结果是否为有效的 JSON 格式
2. 检查 success 字段是否为 true
3. 如果 success 为 true 且有 output 输出，说明任务成功完成
4. 只有当 success 为 false 或没有 output 时才认为任务失败

返回JSON格式：
{
    "success": true/false,
    "completion_rate": 0-100,
    "issues": ["问题1", "问题2", ...],
    "suggestions": ["建议1", "建议2", ...]
}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"任务：{task}\n执行结果：{result}"}
        ]

        try:
            response = await self.chat(messages)
            
            if response and response.get("content"):
                content = response["content"]
                
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    parts = content.split("```")
                    if len(parts) >= 2:
                        content = parts[1].strip()
                
                return json.loads(content)
        except Exception as e:
            logger.error(f"[验证] LLM调用失败: {e}")
        
        return {
            "success": False,
            "completion_rate": 0,
            "issues": ["无法解析结果"],
            "suggestions": ["请重试"]
        }
