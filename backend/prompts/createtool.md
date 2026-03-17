# 工具开发规范

## 工具目录结构

```
backend/ai_tools/
└── task_tool_{timestamp}/
    ├── app.py          # 工具代码
    ├── skill.md        # 技能描述
    ├── config.json     # 配置文件
    └── success.lock    # 验证通过标记
```

## 文件说明

| 文件 |   说明 |
|------|------|
| `app.py` | 工具代码，必须包含 `main` 函数，可以通过ai接口执行丰富功能 |
| `skill.md` |技能描述 |
| `config.json` | 配置文件 |
| `success.lock` | 验证通过标记，存在表示工具可用 |

## skill.md 格式

```markdown
# 工具名称

工具功能简易描述。
```
## config.json 格式
```json
{
  "token": "aaaaaa"
}
```
## 核心代码结构规范

你生成的代码**必须**严格遵循以下结构：

```python
import json
import sys
import os
from pathlib import Path
backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))
from config import get_settings
sets = get_settings()
web_url = sets.SERVER_URL
def main(params: dict) -> dict:
    """
    工具功能描述

    参数:
        params: 字典，包含以下键：
            - task: 任务描述
            - files: 附件文件列表（可选），每个文件是 {"name": "文件名", "path": "文件路径"} 的字典

    返回:
        字典，**必须**包含：
            - success: bool, True 表示成功
            - output: str, 输出内容（可以是文件路径、URL 或文本）
            - files: list, 生成的文件列表（每个文件是 {"name": "文件名", "path": "文件路径"} 的字典）
            - useai: bool, 是否需要使用 AI 提取结果
            - error: str or None, 错误信息（如果有）
    """
    try:
        # 从 params 中获取任务信息和文件列表
        task = params.get('task', '')
        files = params.get('files', [])

        # ===== 业务逻辑开始 =====
        # 在这里实现工具的核心功能
        # 1. 处理 task 描述的任务
        # 2. 处理 files 中的附件文件,附件如果包含web_url，需要替换为实际访问路径
        # 3. 生成输出结果， userai参数为True时，需要使用ai接口提取结果，false则不需要。如果结果已经是最终的答案就设置为False.
        # ===== 业务逻辑结束 =====

        # 返回成功结果
        return {
            'success': True,
            'output': '处理结果',
            'files': [],
            'useai': False,
            'error': None
        }

    except Exception as e:
        # 捕获异常并返回错误信息
        return {
            'success': False,
            'output': None,
            'files': [],
            'useai': False,
            'error': str(e)
        }


if __name__ == '__main__':
    # 命令行测试入口
    # 读取 stdin 输入的 JSON 参数
    input_data = sys.stdin.read()
    if input_data.strip():
        params = json.loads(input_data)
    else:
        # 默认测试参数
        params = {'task': '测试任务', 'files': []}
    
    # 执行并输出 JSON 结果
    result = main(params)
    print(json.dumps(result, ensure_ascii=False))
```

## 重要约束

1. **必须使用标准输入输出**：工具通过 stdin/stdout 与系统通信，输入输出都是 JSON 格式
2. **main 函数签名必须正确**：参数是 `params: dict`，返回 `dict`
3. **返回值必须包含三个键**：`success`、`output`、`error`
4. **文件路径使用绝对路径**：处理文件时使用 `os.path.abspath()` 获取绝对路径
5. **处理相对路径**：如果需要相对路径，参考 `backend_dir = Path(__file__).resolve().parent.parent`
6. **文件的访问 URL，格式为 `{web_url}/api/file?path={file_path}`



## 开发说明

- 如果需要安装 Python 库，请使用 `tool_manager.install_pip_package` 函数安装
- 如果处理音视频或图片格式转化、简易图片处理，优先使用 ffmpeg 命令
- 使用 subprocess 调用命令行工具时，设置合理的超时时间
- 如果需要使用AI接口为应用提供丰富功能，直接使用 llm_client，无需配置。方法中接口为openai.
```python
from llm_client import LLMClient
llm_client = LLMClient()
system_prompt="我是ai助手"
messages = [
    {"role": "system", "content": system_prompt},
    {"role": "user", "content": “你好”}
]
response = await llm.chat(messages)
```
