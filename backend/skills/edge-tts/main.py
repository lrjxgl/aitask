import json
import sys
import os
import subprocess
import asyncio
import shutil
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))


async def extract_text_with_llm(task: str) -> dict:
    """
    使用 LLM 从任务描述中提取要合成的语音内容和性别

    返回:
        {"text": "要合成的文本", "gender": "男/女"}
    """
    try:
        from llm_client import LLMClient

        llm_client = LLMClient()

        prompt = f"""你是一个语音合成任务解析专家。请从用户的任务描述中提取以下信息：

1. **要合成的文本内容**：提取用户想要转换为语音的文字内容（去除所有指令性文字，只保留要朗读的内容）
2. **语音性别**：判断用户想要男声还是女声（默认女声）

用户任务描述：
{task}

请以 JSON 格式返回：
{{
    "text": "要合成的纯文本内容",
    "gender": "男" 或 "女"
}}

注意：
- text 字段只包含要朗读的文字，不要包含任何指令、说明或引号
- gender 根据用户描述判断，如果没有明确说明则默认为"女"
- 只返回 JSON，不要有任何其他内容
"""

        response = await llm_client.chat([
            {"role": "system", "content": "你是一个专门提取语音合成任务信息的助手。"},
            {"role": "user", "content": prompt}
        ])

        content = response.get("content", "")

        # 解析 JSON 响应
        import re
        # 尝试提取 JSON 部分
        json_match = re.search(r'\{[^}]+\}', content)
        if json_match:
            json_str = json_match.group()
            result = json.loads(json_str)
            return {
                "text": result.get("text", "").strip(),
                "gender": result.get("gender", "女").strip()
            }
        else:
            # 如果没有找到 JSON，尝试直接解析整个内容
            result = json.loads(content)
            return {
                "text": result.get("text", "").strip(),
                "gender": result.get("gender", "女").strip()
            }

    except Exception as e:
        print(f"[LLM提取] 失败: {e}", file=sys.stderr)
        # 如果 LLM 提取失败，使用简单的关键词过滤
        text = task
        tts_keywords = ['tts', '文字转语音', '语音合成', '朗读', '配音', '转成语音', '生成语音', '@技能', '内容：', '"', '"']
        for keyword in tts_keywords:
            text = text.replace(keyword, '').strip()

        gender = "女"
        if "男" in task or "男生" in task or "男声" in task:
            gender = "男"

        return {"text": text, "gender": gender}


async def generate_speech_with_python(text: str, voice: str, output_path: Path) -> bool:
    """使用 Python edge-tts 库生成语音"""
    try:
        import edge_tts

        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(str(output_path))
        return True
    except Exception as e:
        print(f"Python edge-tts 失败: {e}", file=sys.stderr)
        return False


def generate_speech_with_cli(text: str, voice: str, output_path: Path) -> bool:
    """使用 edge-tts CLI 生成语音"""
    try:
        # 查找 edge-tts 可执行文件
        edge_tts_cmd = shutil.which('edge-tts')

        if not edge_tts_cmd:
            # 尝试使用 python -m edge_tts
            cmd = [
                sys.executable, '-m', 'edge_tts',
                '--voice', voice,
                '--text', text,
                '--write-media', str(output_path)
            ]
        else:
            cmd = [
                edge_tts_cmd,
                '--voice', voice,
                '--text', text,
                '--write-media', str(output_path)
            ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8'
        )

        return result.returncode == 0
    except Exception as e:
        print(f"CLI edge-tts 失败: {e}", file=sys.stderr)
        return False


def main(params: dict) -> dict:
    """
    Edge-TTS 文字转语音技能

    使用微软 Edge 语音将文字转换为音频文件。支持多种语音、语言、语速和音调调节。

    参数:
        params: 字典，包含以下键：
            - task: 任务描述，包含要转换的文字和相关参数
            - files: 附件文件列表（可选）

    返回:
        字典，包含：
            - success: bool, True 表示成功
            - output: str, 输出内容或文件路径
            - files: list, 生成的音频文件列表
            - useai: bool, 是否需要使用 AI 提取结果
            - error: str or None, 错误信息
    """
    try:
        # 从 params 中获取任务信息
        task = params.get('task', '')
        files = params.get('files', [])

        # 使用 LLM 提取要合成的文本和性别
        extracted = asyncio.run(extract_text_with_llm(task))
        text = extracted.get("text", "").strip()
        gender = extracted.get("gender", "女")

        if not text:
            return {
                'success': False,
                'output': None,
                'files': [],
                'useai': False,
                'error': '未提供要转换的文字内容'
            }

        # 确定输出目录
        outputs_dir = backend_dir / 'outputs'
        outputs_dir.mkdir(parents=True, exist_ok=True)

        # 生成输出文件名
        import re
        # 使用文字的前20个字符作为文件名（去除特殊字符）
        safe_text = re.sub(r'[^\w\u4e00-\u9fff]', '_', text[:20])
        output_filename = f"tts_{safe_text}.mp3"
        output_path = outputs_dir / output_filename

        # 检测语言并选择合适的语音
        if any('\u4e00' <= char <= '\u9fff' for char in text):
            # 包含中文字符，使用中文语音
            if gender == "男":
                voice = 'zh-CN-YunxiNeural'  # 中文男声
            else:
                voice = 'zh-CN-XiaoxiaoNeural'  # 中文女声
        elif text.isascii():
            # 纯英文，使用英文语音
            if gender == "男":
                voice = 'en-US-GuyNeural'  # 英文男声
            else:
                voice = 'en-US-MichelleNeural'  # 英文女声
        else:
            # 默认使用中文语音
            if gender == "男":
                voice = 'zh-CN-YunxiNeural'
            else:
                voice = 'zh-CN-XiaoxiaoNeural'

        # 尝试使用 Python 库生成语音
        success = False
        try:
            # 首先尝试使用 Python edge-tts 库
            success = asyncio.run(generate_speech_with_python(text, voice, output_path))
        except Exception as e:
            print(f"Python 库调用失败: {e}", file=sys.stderr)

        # 如果 Python 库失败，尝试 CLI
        if not success:
            success = generate_speech_with_cli(text, voice, output_path)

        if not success:
            return {
                'success': False,
                'output': None,
                'files': [],
                'useai': False,
                'error': '语音合成失败，请确保已安装 edge-tts: pip install edge-tts'
            }

        # 检查输出文件是否生成
        if not output_path.exists():
            return {
                'success': False,
                'output': None,
                'files': [],
                'useai': False,
                'error': '音频文件未生成'
            }

        # 返回成功结果
        return {
            'success': True,
            'output': f'语音合成成功！\n文字内容: {text[:50]}{"..." if len(text) > 50 else ""}\n语音: {voice} ({gender}声)\n输出文件: {output_filename}',
            'files': [{
                'name': output_filename,
                'path': str(output_path),
                'size': output_path.stat().st_size
            }],
            'useai': False,
            'error': None
        }

    except Exception as e:
        import traceback
        return {
            'success': False,
            'output': None,
            'files': [],
            'useai': False,
            'error': f'{str(e)}\n{traceback.format_exc()}'
        }


if __name__ == '__main__':
    # 命令行测试入口
    input_data = sys.stdin.read()
    if input_data.strip():
        params = json.loads(input_data)
    else:
        # 默认测试参数
        params = {'task': '你好，这是一个测试', 'files': []}

    result = main(params)
    print(json.dumps(result, ensure_ascii=False))
