"""
TTS (Text-to-Speech) 语音合成模块

使用 edge-tts 库将文字转换为语音文件
"""

import asyncio
import tempfile
import os
from pathlib import Path
from typing import Optional


# 男声和女声对应的语音名称
VOICE_MAP = {
    "男": "zh-CN-YunxiNeural",      # 中文男声
    "女": "zh-CN-XiaoxiaoNeural",   # 中文女声
    "male": "en-US-GuyNeural",      # 英文男声
    "female": "en-US-MichelleNeural" # 英文女声
}


def tts(text: str = "要合成的文本", gender: str = "男") -> Optional[str]:
    """
    合成 TTS 语音

    参数:
        text: 要合成的文本内容
        gender: 语音性别，可选 "男" 或 "女"（默认"男"）

    返回:
        生成的音频文件路径，失败返回 None
    """
    try:
        # 获取对应的语音
        voice = VOICE_MAP.get(gender, VOICE_MAP["男"])

        # 检测文本语言
        if any('\u4e00' <= char <= '\u9fff' for char in text):
            # 中文，使用中文语音
            if gender == "女":
                voice = "zh-CN-XiaoxiaoNeural"
            else:
                voice = "zh-CN-YunxiNeural"
        else:
            # 英文或其他语言
            if gender == "女":
                voice = "en-US-MichelleNeural"
            else:
                voice = "en-US-GuyNeural"

        # 生成输出文件路径
        # 使用 outputs 目录
        backend_dir = Path(__file__).resolve().parent.parent
        outputs_dir = backend_dir / "outputs"
        outputs_dir.mkdir(parents=True, exist_ok=True)

        # 生成文件名
        import re
        safe_text = re.sub(r'[^\w\u4e00-\u9fff]', '_', text[:20])
        output_filename = f"tts_{safe_text}.mp3"
        output_path = outputs_dir / output_filename

        # 使用 edge-tts 生成语音
        result = asyncio.run(_generate_speech(text, voice, output_path))

        if result and output_path.exists():
            return str(output_path)
        else:
            return None

    except Exception as e:
        print(f"[TTS] 语音合成失败: {e}")
        return None


async def _generate_speech(text: str, voice: str, output_path: Path) -> bool:
    """
    使用 edge-tts 生成语音文件

    参数:
        text: 要合成的文本
        voice: 语音名称
        output_path: 输出文件路径

    返回:
        是否成功
    """
    try:
        import edge_tts

        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(str(output_path))
        return True
    except Exception as e:
        print(f"[TTS] 生成语音失败: {e}")
        return False


def tts_with_options(
    text: str = "要合成的文本",
    voice: str = "zh-CN-YunxiNeural",
    output_dir: Optional[str] = None,
    filename: Optional[str] = None
) -> Optional[str]:
    """
    带更多选项的 TTS 合成

    参数:
        text: 要合成的文本内容
        voice: 语音名称（如 zh-CN-YunxiNeural）
        output_dir: 输出目录（默认使用 backend/outputs）
        filename: 输出文件名（默认自动生成）

    返回:
        生成的音频文件路径，失败返回 None
    """
    try:
        # 确定输出目录
        if output_dir:
            outputs_dir = Path(output_dir)
        else:
            backend_dir = Path(__file__).resolve().parent.parent
            outputs_dir = backend_dir / "outputs"

        outputs_dir.mkdir(parents=True, exist_ok=True)

        # 确定文件名
        if filename:
            output_path = outputs_dir / filename
        else:
            import re
            safe_text = re.sub(r'[^\w\u4e00-\u9fff]', '_', text[:20])
            output_path = outputs_dir / f"tts_{safe_text}.mp3"

        # 生成语音
        result = asyncio.run(_generate_speech(text, voice, output_path))

        if result and output_path.exists():
            return str(output_path)
        else:
            return None

    except Exception as e:
        print(f"[TTS] 语音合成失败: {e}")
        return None


if __name__ == "__main__":
    # 测试代码
    print("测试 TTS 语音合成...")

    # 测试中文男声
    result1 = tts("你好，这是一个测试", gender="男")
    if result1:
        print(f"男声合成成功: {result1}")
    else:
        print("男声合成失败")

    # 测试中文女声
    result2 = tts("你好，这是一个测试", gender="女")
    if result2:
        print(f"女声合成成功: {result2}")
    else:
        print("女声合成失败")
