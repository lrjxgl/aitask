import json
import os
from pathlib import Path
from typing import Dict, Any, List, Callable
from datetime import datetime
import shutil


async def generate_app_structure(task: str, app_description: str, llm_client) -> Dict[str, Any]:
    """
    第一步：生成应用结构和文件列表（不含具体内容）

    参数:
        task: 任务描述
        app_description: 应用详细描述
        llm_client: LLM 客户端实例

    返回:
        包含应用结构和文件列表的字典
    """
    system_prompt = """你是一个HTML5前端架构师。请根据用户需求设计应用结构。

**任务：**
分析用户需求，设计HTML5应用的结构，列出所有需要的文件。

**输出要求：**
返回JSON格式，包含应用结构和文件列表（不含文件内容）：

```json
{
    "app_name": "应用名称",
    "app_type": "html5",
    "description": "应用功能描述",
    "files": [
        {
            "filename": "index.html",
            "description": "主页面，包含页面结构和基础样式"
        },
        {
            "filename": "style.css",
            "description": "样式文件，包含响应式布局"
        },
        {
            "filename": "app.js",
            "description": "主要逻辑，包含事件处理和DOM操作"
        }
    ],
    "run_command": "直接打开 index.html",
    "install_command": ""
}
```

**设计原则：**
- 文件职责单一，避免过大文件
- HTML、CSS、JS分离，便于维护
- 复杂功能拆分为多个JS文件
- 只返回文件列表和描述，不要文件内容

只返回JSON，不要其他说明。"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"应用需求：{task}\n详细描述：{app_description}"}
    ]

    response = await llm_client.chat(messages)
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
        return result
    except json.JSONDecodeError:
        # 默认结构
        return {
            "app_name": "generated_app",
            "app_type": "html5",
            "description": app_description,
            "files": [
                {"filename": "index.html", "description": "主页面"},
                {"filename": "style.css", "description": "样式文件"},
                {"filename": "script.js", "description": "脚本文件"}
            ],
            "run_command": "直接打开 index.html",
            "install_command": ""
        }


async def generate_file_content(filename: str, file_description: str, app_structure: Dict[str, Any], task: str, llm_client, generated_contents: Dict[str, str] = None) -> str:
    """
    第二步：生成单个文件的内容

    参数:
        filename: 文件名
        file_description: 文件描述
        app_structure: 应用整体结构信息
        task: 原始任务描述
        llm_client: LLM 客户端实例
        generated_contents: 已生成的文件内容字典 {filename: content}

    返回:
        文件内容字符串
    """
    app_name = app_structure.get("app_name", "应用")
    all_files = app_structure.get("files", [])
    generated_contents = generated_contents or {}

    # 构建待生成文件列表
    pending_files = [f.get('filename', '') for f in all_files if f.get('filename') != filename and f.get('filename') not in generated_contents]
    pending_files_str = ", ".join(pending_files) if pending_files else "无"

    file_type = filename.split('.')[-1] if '.' in filename else 'html'

    if file_type == 'html':
        type_prompt = """生成完整的HTML5文件，包含：
- 标准HTML5文档结构
- 引入CSS和JS文件（使用相对路径，如：style.css、script.js）
- 语义化标签
- 必要的meta标签"""
    elif file_type == 'css':
        type_prompt = """生成完整的CSS样式文件"""
    elif file_type == 'js':
        type_prompt = """生成完整的JavaScript文件"""
    else:
        type_prompt = f"生成完整的{type_prompt}文件"

    system_prompt = f"""你是一个HTML5前端开发专家。请生成高质量的文件内容。

**项目信息：**
- 应用名称：{app_name}
- 当前文件：{filename}
- 文件描述：{file_description}
- 待生成文件：{pending_files_str}

**生成要求：**
{type_prompt}

**注意事项：**
- 代码完整可运行
- 添加适当注释
- 与其他文件正确引用
- 只返回代码内容，不要Markdown代码块标记"""

    # 构建消息历史：系统提示 + 已生成文件内容（作为历史消息）+ 当前请求
    messages = [{"role": "system", "content": system_prompt}]

    # 将已生成的文件内容作为历史消息加入
    for fname, fcontent in generated_contents.items():
        # 完整传递已生成文件内容
        messages.append({
            "role": "assistant",
            "content": f"已生成文件 {fname} 的内容：\n```{fname.split('.')[-1]}\n{fcontent}\n```"
        })

    # 添加当前用户请求
    messages.append({
        "role": "user",
        "content": f"请生成文件 {filename} 的完整内容，确保与上述已生成的文件正确配合。\n\n原始需求：{task}"
    })

    response = await llm_client.chat(messages)
    content = response.get("content", "") or ""

    # 去除可能的代码块标记
    content = content.strip()
    if content.startswith("```"):
        lines = content.split("\n")
        if len(lines) > 1:
            # 去除第一行和最后一行的 ```
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            content = "\n".join(lines).strip()

    return content


async def generate_app_code(app_description: str, task: str, llm_client, on_progress: Callable = None) -> Dict[str, Any]:
    """
    分步生成应用代码：先生成结构，再逐个生成文件

    参数:
        app_description: 应用详细描述
        task: 任务描述
        llm_client: LLM 客户端实例
        on_progress: 进度回调函数，接收 {"current": int, "total": int, "filename": str} 参数

    返回:
        包含应用代码的字典
    """
    # 第一步：生成应用结构
    if on_progress:
        await on_progress({"current": 0, "total": 1, "filename": "正在规划应用结构..."})

    app_structure = await generate_app_structure(task, app_description, llm_client)

    # 获取文件列表
    files_list = app_structure.get("files", [])
    if not files_list:
        files_list = [{"filename": "index.html", "description": "主页面"}]

    total_files = len(files_list)
    generated_files = {}

    # 第二步：逐个生成文件内容
    for idx, file_info in enumerate(files_list):
        filename = file_info.get("filename", f"file_{idx}")
        file_description = file_info.get("description", "")

        if on_progress:
            await on_progress({
                "current": idx + 1,
                "total": total_files,
                "filename": filename
            })

        # 生成文件内容，传递已生成的文件内容作为上下文
        content = await generate_file_content(
            filename,
            file_description,
            app_structure,
            task,
            llm_client,
            generated_files  # 传递已生成的文件内容
        )

        generated_files[filename] = content

    # 返回完整的应用代码
    return {
        "app_name": app_structure.get("app_name", "generated_app"),
        "app_type": "html5",
        "description": app_structure.get("description", app_description),
        "files": generated_files,
        "run_command": app_structure.get("run_command", "直接打开 index.html"),
        "install_command": app_structure.get("install_command", "")
    }


class AppCreator:
    def __init__(self, apps_dir: str = None):
        if apps_dir:
            self.apps_dir = Path(apps_dir)
        else:
            self.apps_dir = Path(__file__).parent / "apps"
        self.apps_dir.mkdir(parents=True, exist_ok=True)

    def _generate_unique_dir_name(self, base_name: str = None) -> str:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if base_name:
            # 只保留英文字母、数字和下划线
            safe_name = "".join(c for c in base_name if (c.isascii() and c.isalnum()) or c == "_").strip()
            # 移除连续的下划线
            import re
            safe_name = re.sub(r'_+', '_', safe_name)
            if not safe_name:
                safe_name = "app"
            return f"{safe_name}_{timestamp}"
        return f"app_{timestamp}"

    def _find_unique_dir(self, dir_name: str) -> Path:
        app_dir = self.apps_dir / dir_name
        counter = 1
        while app_dir.exists():
            app_dir = self.apps_dir / f"{dir_name}_{counter}"
            counter += 1
        return app_dir

    def _add_version_to_html(self, html_content: str, version: str) -> str:
        """
        在 index.html 中的 css/js 引用链接后添加版本号参数
        例如: style.css -> style.css?v=20240313230145
        """
        import re

        # 处理 link 标签中的 href (CSS 文件)
        def add_version_to_link(match):
            href = match.group(1)
            # 如果已经有查询参数，追加版本号；否则添加 ?v=version
            if '?' in href:
                return f'href="{href}&v={version}"'
            else:
                return f'href="{href}?v={version}"'

        # 处理 script 标签中的 src (JS 文件)
        def add_version_to_script(match):
            src = match.group(1)
            # 如果已经有查询参数，追加版本号；否则添加 ?v=version
            if '?' in src:
                return f'src="{src}&v={version}"'
            else:
                return f'src="{src}?v={version}"'

        # 匹配 link 标签的 href 属性（只处理 .css 文件）
        html_content = re.sub(
            r'href="([^"]+\.css(?:\?[^"]*)?)"',
            add_version_to_link,
            html_content
        )

        # 匹配 script 标签的 src 属性（只处理 .js 文件）
        html_content = re.sub(
            r'src="([^"]+\.js(?:\?[^"]*)?)"',
            add_version_to_script,
            html_content
        )

        return html_content

    async def create_app(self, app_result: Dict[str, Any]) -> Dict[str, Any]:
        app_name = app_result.get("app_name", "generated_app")
        app_type = app_result.get("app_type", "html5")
        app_description = app_result.get("description", "")
        app_files = app_result.get("files", {})
        run_command = app_result.get("run_command", "直接打开 index.html")
        install_command = app_result.get("install_command", "")

        # 使用传入的版本号，如果没有则生成新的（时间戳格式）
        version = app_result.get("version")
        if not version:
            version = datetime.now().strftime("%Y%m%d%H%M%S")

        unique_dir_name = self._generate_unique_dir_name(app_name)
        app_dir = self._find_unique_dir(unique_dir_name)
        app_dir.mkdir(parents=True, exist_ok=True)

        created_files = []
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

            # 如果是 index.html，添加版本号到引用的 css/js 文件
            if file_name == "index.html":
                content = self._add_version_to_html(content, version)

            if file_name.endswith(".json"):
                try:
                    if isinstance(file_content, dict):
                        content = json.dumps(file_content, indent=2, ensure_ascii=False)
                except:
                    pass

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)

            created_files.append({
                "name": file_name,
                "path": str(file_path)
            })

        metadata = {
            "app_name": app_name,
            "app_type": app_type,
            "description": app_description,
            "created_at": datetime.now().isoformat(),
            "version": version,
            "run_command": run_command,
            "install_command": install_command,
            "files": [f["name"] for f in created_files]
        }

        metadata_file = app_dir / "app.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

        return {
            "success": True,
            "app_id": app_dir.name,
            "app_name": app_name,
            "app_type": app_type,
            "app_path": str(app_dir),
            "description": app_description,
            "files": created_files,
            "run_command": run_command,
            "install_command": install_command,
            "metadata_file": str(metadata_file)
        }

    def list_apps(self) -> List[Dict[str, Any]]:
        apps = []
        if not self.apps_dir.exists():
            return apps

        for item in self.apps_dir.iterdir():
            if item.is_dir():
                metadata_file = item / "app.json"
                if metadata_file.exists():
                    try:
                        with open(metadata_file, 'r', encoding='utf-8') as f:
                            metadata = json.load(f)
                        metadata["app_id"] = item.name
                        metadata["app_path"] = str(item)
                        apps.append(metadata)
                    except:
                        pass
                else:
                    apps.append({
                        "app_id": item.name,
                        "app_path": str(item),
                        "app_name": item.name,
                        "app_type": "unknown",
                        "description": "",
                        "created_at": ""
                    })

        return sorted(apps, key=lambda x: x.get("created_at", ""), reverse=True)

    def get_app(self, app_id: str) -> Dict[str, Any]:
        app_dir = self.apps_dir / app_id
        if not app_dir.exists():
            return None

        metadata_file = app_dir / "app.json"
        if metadata_file.exists():
            try:
                with open(metadata_file, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
                metadata["app_id"] = app_id
                metadata["app_path"] = str(app_dir)
                return metadata
            except:
                pass

        files = []
        for f in app_dir.rglob("*"):
            if f.is_file():
                files.append({
                    "name": f.name,
                    "path": str(f)
                })

        return {
            "app_id": app_id,
            "app_path": str(app_dir),
            "app_name": app_id,
            "app_type": "unknown",
            "description": "",
            "created_at": "",
            "files": files
        }

    def delete_app(self, app_id: str) -> bool:
        app_dir = self.apps_dir / app_id
        if app_dir.exists() and app_dir.is_dir():
            shutil.rmtree(app_dir)
            return True
        return False

    def generate_response(self, result: Dict[str, Any]) -> str:
        app_name = result.get("app_name", "generated_app")
        app_type = result.get("app_type", "html5")
        app_description = result.get("description", "")
        created_files = result.get("files", [])
        run_command = result.get("run_command", "直接打开 index.html")
        install_command = result.get("install_command", "")

        files_list = "\n".join([f"- {f['name']}" for f in created_files])

        return f"""应用创建成功！

**应用ID：** {result.get('app_id', '')}
**应用名称：** {app_name}
**应用类型：** {app_type}
**应用描述：** {app_description}

**文件列表：**
{files_list}

**安装命令：** {install_command if install_command else "无需额外安装"}
**运行命令：** {run_command}

**应用目录：** {result.get('app_path', '')}"""

    async def handle_app(
        self,
        task: str,
        llm_client,
        conversation_history: List[Dict] = None,
        on_progress: Callable = None
    ) -> Dict[str, Any]:

        async def app_progress_callback(progress_info):
            if on_progress:
                await on_progress({
                    "status": "generating_file",
                    "message": f"正在生成文件 {progress_info['current']}/{progress_info['total']}: {progress_info['filename']}"
                })

        if on_progress:
            await on_progress({
                "status": "planning_structure",
                "message": "正在规划应用结构..."
            })

        app_result = await generate_app_code(task, task, llm_client, app_progress_callback)

        if on_progress:
            await on_progress({
                "status": "creating_files",
                "message": "正在写入文件..."
            })

        create_result = await self.create_app(app_result)

        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"[应用创建] 应用名称: {create_result.get('app_name')}")
        logger.info(f"[应用创建] 应用类型: {create_result.get('app_type')}")
        logger.info(f"[应用创建] 创建文件: {len(create_result.get('files', []))} 个")

        response_text = self.generate_response(create_result)

        from agent import get_file_url
        app_files = create_result.get("files", [])
        for f in app_files:
            if 'path' in f:
                f['url'] = get_file_url(f['path'])

        return {
            "success": True,
            "type": "app",
            "app_name": create_result.get("app_name"),
            "app_type": create_result.get("app_type"),
            "app_path": create_result.get("app_path"),
            "files": app_files,
            "run_command": create_result.get("run_command"),
            "install_command": create_result.get("install_command"),
            "response": response_text
        }


def extract_target_files(feedback: str, existing_files: List[str]) -> List[str]:
    """
    从用户反馈中提取指定要修改的文件名
    如果用户指定了文件，则返回指定文件列表；否则返回所有文件
    """
    import re

    # 常见的前端文件名模式
    file_patterns = [
        r'index\.html',
        r'[\w\-]+\.html',
        r'[\w\-]+\.css',
        r'[\w\-]+\.js',
        r'app\.css',
        r'app\.js',
        r'style\.css',
        r'script\.js',
        r'main\.css',
        r'main\.js'
    ]

    found_files = []
    feedback_lower = feedback.lower()

    # 检查反馈中是否提到了具体的文件名
    for filename in existing_files:
        # 检查文件名（不含扩展名）或完整文件名是否在反馈中
        name_without_ext = filename.rsplit('.', 1)[0] if '.' in filename else filename
        patterns = [
            rf'\b{re.escape(filename)}\b',
            rf'\b{re.escape(name_without_ext)}\b'
        ]

        for pattern in patterns:
            if re.search(pattern, feedback_lower):
                if filename not in found_files:
                    found_files.append(filename)
                break

    # 如果找到了指定的文件，返回这些文件；否则返回所有文件
    return found_files if found_files else existing_files


async def optimize_app_code(app_id: str, feedback: str, app_info: Dict[str, Any], llm_client, on_progress: Callable = None) -> Dict[str, Any]:
    """
    基于用户反馈优化现有应用

    参数:
        app_id: 应用ID
        feedback: 用户优化反馈
        app_info: 当前应用信息
        llm_client: LLM 客户端实例
        on_progress: 进度回调函数

    返回:
        优化后的应用代码字典
    """
    app_name = app_info.get("app_name", "应用")
    app_description = app_info.get("description", "")
    existing_files = app_info.get("files", [])
    app_path = app_info.get("app_path", "")

    # 标准化文件列表
    file_names = []
    for file_info in existing_files:
        if isinstance(file_info, dict):
            file_names.append(file_info.get("name", ""))
        else:
            file_names.append(str(file_info))

    # 读取现有文件内容
    existing_contents = {}
    if app_path:
        app_dir = Path(app_path)
        for file_name in file_names:
            if not file_name:
                continue
            file_path = app_dir / file_name
            if file_path.exists():
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        existing_contents[file_name] = f.read()
                except Exception as e:
                    print(f"[优化应用] 读取文件失败 {file_name}: {e}")

    # 从用户反馈中提取指定要修改的文件
    files_to_modify = extract_target_files(feedback, list(existing_contents.keys()))
    print(f"[优化应用] 用户反馈: {feedback}")
    print(f"[优化应用] 将修改的文件: {files_to_modify}")

    # 逐个优化文件
    optimized_files = {}
    total_files = len(files_to_modify)

    for idx, filename in enumerate(files_to_modify):
        if on_progress:
            await on_progress({
                "current": idx + 1,
                "total": total_files,
                "filename": filename
            })

        existing_content = existing_contents.get(filename, "")

        # 构建优化阶段的消息：系统提示 + 所有现有文件内容（作为历史消息）+ 优化请求
        optimization_messages = [{"role": "system", "content": "你是一个专业的HTML5前端开发专家，擅长代码优化。"}]

        # 将所有现有文件内容作为历史消息加入（包括已优化的文件）
        for fname, fcontent in existing_contents.items():
            if fname in optimized_files:
                # 如果已经优化过，使用优化后的内容
                optimization_messages.append({
                    "role": "assistant",
                    "content": f"已优化文件 {fname} 的内容：\n```{fname.split('.')[-1]}\n{optimized_files[fname]}\n```"
                })
            else:
                # 未优化的文件使用原内容
                optimization_messages.append({
                    "role": "assistant",
                    "content": f"现有文件 {fname} 的内容：\n```{fname.split('.')[-1]}\n{fcontent}\n```"
                })

        # 添加当前优化请求
        optimization_messages.append({
            "role": "user",
            "content": f"""请基于以下用户反馈优化文件 {filename}：

**用户优化反馈：**
{feedback}

**当前文件 {filename} 的内容：**
```{filename.split('.')[-1]}
{existing_content}
```

**优化要求：**
1. 基于用户反馈进行针对性优化
2. 保持代码结构和风格一致
3. 确保与其他文件的兼容性
4. 只返回优化后的完整文件内容
5. 不要包含Markdown代码块标记

请生成优化后的完整文件内容："""
        })

        try:
            response = await llm_client.chat(optimization_messages)
            optimized_content = response.get("content", "") or ""

            # 去除可能的代码块标记
            optimized_content = optimized_content.strip()
            if optimized_content.startswith("```"):
                lines = optimized_content.split("\n")
                if len(lines) > 1:
                    if lines[0].startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].startswith("```"):
                        lines = lines[:-1]
                    optimized_content = "\n".join(lines).strip()

            optimized_files[filename] = optimized_content
        except Exception as e:
            print(f"[优化应用] 优化文件 {filename} 失败: {e}")
            # 如果优化失败，保留原文件内容
            optimized_files[filename] = existing_content

    return {
        "app_name": app_name,
        "app_type": "html5",
        "description": f"{app_description}\n\n优化：{feedback}",
        "files": optimized_files,
        "run_command": "直接打开 index.html",
        "install_command": "",
        "is_optimization": True,
        "original_app_id": app_id
    }


async def create_app(app_result: Dict[str, Any], apps_dir: str = None) -> Dict[str, Any]:
    creator = AppCreator(apps_dir)
    return await creator.create_app(app_result)


def list_apps(apps_dir: str = None) -> List[Dict[str, Any]]:
    creator = AppCreator(apps_dir)
    return creator.list_apps()


def get_app(app_id: str, apps_dir: str = None) -> Dict[str, Any]:
    creator = AppCreator(apps_dir)
    return creator.get_app(app_id)


def delete_app(app_id: str, apps_dir: str = None) -> bool:
    creator = AppCreator(apps_dir)
    return creator.delete_app(app_id)
