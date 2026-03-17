#!/usr/bin/env python3
"""
PDF Generator Skill - Generate PDF from AI-created Markdown
Uses pandoc for Markdown to PDF conversion
"""

import json
import sys
import os
import asyncio
import tempfile
import subprocess
import shutil
from pathlib import Path

tool_dir = Path(__file__).resolve().parent
backend_dir = tool_dir.parent.parent
sys.path.insert(0, str(backend_dir))


async def generate_markdown_with_ai(task: str) -> tuple:
    """Generate markdown content using llm_client"""
    try:
        from llm_client import LLMClient
        
        client = LLMClient()
        
        prompt = f"""请根据用户提供纯文本内容进行专业的Markdown排版。

用户内容：{task}
不要更改用户的内容。
"""

        messages = [
            {"role": "system", "content": "你是一个专业的文档生成助手，擅长生成各种类型的Markdown文档。"},
            {"role": "user", "content": prompt}
        ]
        
        result = await client.chat(messages)
        content = result.get("content", "")
        
        if content:
            return content, None
        else:
            return None, "AI返回内容为空"
            
    except Exception as e:
        return None, f"调用AI失败: {str(e)}"


def convert_markdown_to_pdf(markdown: str, output_path: str) -> tuple:
    """Convert markdown to PDF using pandoc"""
    try:
        pandoc_path = shutil.which('pandoc')
        if not pandoc_path:
            program_files = os.environ.get('ProgramFiles', 'C:\\Program Files')
            pandoc_paths = [
                os.path.join(program_files, 'Pandoc', 'pandoc.exe'),
                os.path.join(program_files, '(x86)', 'Pandoc', 'pandoc.exe'),
                'C:\\Program Files\\Pandoc\\pandoc.exe',
                'C:\\Program Files (x86)\\Pandoc\\pandoc.exe'
            ]
            for p in pandoc_paths:
                if os.path.exists(p):
                    pandoc_path = p
                    break
        
        if not pandoc_path:
            return False, "未找到 pandoc，请确保已安装 pandoc 并添加到 PATH"
        
        xelatex_path = shutil.which('xelatex')
        if not xelatex_path:
            program_files = os.environ.get('ProgramFiles', 'C:\\Program Files')
            program_files_x86 = os.environ.get('ProgramFiles(x86)', 'C:\\Program Files (x86)')
            xelatex_paths = [
                os.path.join(program_files, 'MiKTeX', 'miktex', 'bin', 'x64', 'xelatex.exe'),
                os.path.join(program_files, 'MiKTeX', 'miktex', 'bin', 'xelatex.exe'),
                os.path.join(program_files_x86, 'MiKTeX', 'miktex', 'bin', 'x64', 'xelatex.exe'),
                os.path.join(program_files_x86, 'MiKTeX', 'miktex', 'bin', 'xelatex.exe'),
                'C:\\Program Files\\MiKTeX\\miktex\\bin\\x64\\xelatex.exe',
                'C:\\Program Files (x86)\\MiKTeX\\miktex\\bin\\x64\\xelatex.exe'
            ]
            for p in xelatex_paths:
                if os.path.exists(p):
                    xelatex_path = p
                    break
        
        pdflatex_path = None
        if not xelatex_path:
            pdflatex_path = shutil.which('pdflatex')
            if not pdflatex_path:
                program_files = os.environ.get('ProgramFiles', 'C:\\Program Files')
                program_files_x86 = os.environ.get('ProgramFiles(x86)', 'C:\\Program Files (x86)')
                pdflatex_paths = [
                    os.path.join(program_files, 'MiKTeX', 'miktex', 'bin', 'x64', 'pdflatex.exe'),
                    os.path.join(program_files, 'MiKTeX', 'miktex', 'bin', 'pdflatex.exe'),
                    os.path.join(program_files_x86, 'MiKTeX', 'miktex', 'bin', 'x64', 'pdflatex.exe'),
                    os.path.join(program_files_x86, 'MiKTeX', 'miktex', 'bin', 'pdflatex.exe'),
                    'C:\\Program Files\\MiKTeX\\miktex\\bin\\x64\\pdflatex.exe',
                    'C:\\Program Files (x86)\\MiKTeX\\miktex\\bin\\x64\\pdflatex.exe'
                ]
                for p in pdflatex_paths:
                    if os.path.exists(p):
                        pdflatex_path = p
                        break
        
        if not xelatex_path and not pdflatex_path:
            return False, "未找到 xelatex 或 pdflatex，请确保已安装 MiKTeX"
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as f:
            f.write(markdown)
            md_file = f.name
        
        if xelatex_path:
            cmd = [
                pandoc_path, md_file, '-o', output_path,
                '--pdf-engine', xelatex_path,
                '--wrap=auto',
                '-V', 'CJKmainfont=SimSun',
                '-V', 'fontsize=14pt',
                '-V', 'geometry:margin=1cm'
            ]
        else:
            cmd = [
                pandoc_path, md_file, '-o', output_path,
                '--pdf-engine', pdflatex_path,
                '--wrap=auto',
                '-V', 'fontsize=14pt',
                '-V', 'geometry:margin=1cm'
            ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            encoding='utf-8',
            errors='replace'
        )
        
        try:
            os.unlink(md_file)
        except:
            pass
        
        if result.returncode == 0 and os.path.exists(output_path):
            return True, None
        else:
            return False, f"pandoc转换失败: {result.stderr}"
            
    except FileNotFoundError:
        return False, "未找到 pandoc，请确保已安装 pandoc"
    except Exception as e:
        return False, f"转换失败: {str(e)}"


async def main_async(params: dict) -> dict:
    """
    工具功能描述：根据用户需求使用AI生成Markdown文档并转换为PDF

    参数:
        params: 字典，包含以下键：
            - task: 任务描述
            - files: 附件文件列表（可选）
            - context: 上下文内容（可选），包含上一轮的对话内容

    返回:
        字典，必须包含：
            - success: True/False
            - output: 输出内容
            - error: 错误信息（如果有）
    """
    try:
        task = params.get('task', '')
        files = params.get('files', [])
        context = params.get('context', '')
        
        if not task and not context:
            return {
                'success': False,
                'output': None,
                'error': '未提供任务描述或上下文内容'
            }
        
        content_source = context if context else task
        
        print("正在生成文档内容...", file=sys.stderr)
        markdown_content, error = await generate_markdown_with_ai(content_source)
        
        if error:
            return {
                'success': False,
                'output': None,
                'error': error
            }
        
        output_dir = os.environ.get('TEMP', os.path.dirname(os.path.abspath(__file__)))
        output_filename = f"document_{os.getpid()}.pdf"
        output_path = os.path.join(output_dir, output_filename)
        
        print("正在生成PDF...", file=sys.stderr)
        
        success, error = convert_markdown_to_pdf(markdown_content, output_path)
        
        if success:
            file_size = os.path.getsize(output_path)
            return {
                'success': True,
                'output': f"PDF已生成: {output_path}",
                'error': None
            }
        else:
            return {
                'success': False,
                'output': None,
                'error': error
            }

    except Exception as e:
        return {
            'success': False,
            'output': None,
            'error': str(e)
        }


def main(params):
    """
    工具功能描述：根据用户需求使用AI生成Markdown文档并转换为PDF

    参数:
        params: 字典，包含以下键：
            - task: 任务描述
            - files: 附件文件列表（可选）
            - context: 上下文内容（可选），包含上一轮的对话内容

    返回:
        字典，必须包含：
            - success: True/False
            - output: 输出内容
            - error: 错误信息（如果有）
    """
    try:
        task = params.get('task', '')
        files = params.get('files', [])
        context = params.get('context', '')
        
        if not task and not context:
            return {
                'success': False,
                'output': None,
                'error': '未提供任务描述或上下文内容'
            }
        
        content_source = context if context else task
        
        print("正在生成文档内容...", file=sys.stderr)
        markdown_content, error = asyncio.run(generate_markdown_with_ai(content_source))
        
        if error:
            return {
                'success': False,
                'output': None,
                'error': error
            }
        
        output_dir = os.environ.get('TEMP', os.path.dirname(os.path.abspath(__file__)))
        output_filename = f"document_{os.getpid()}.pdf"
        output_path = os.path.join(output_dir, output_filename)
        
        print("正在生成PDF...", file=sys.stderr)
        
        success, error = convert_markdown_to_pdf(markdown_content, output_path)
        
        if success:
            file_size = os.path.getsize(output_path)
            return {
                'success': True,
                'output': f"PDF已生成: {output_path}",
                'error': None
            }
        else:
            return {
                'success': False,
                'output': None,
                'error': error
            }

    except Exception as e:
        return {
            'success': False,
            'output': None,
            'error': str(e)
        }


if __name__ == '__main__':
    input_data = sys.stdin.read()
    if input_data.strip():
        params = json.loads(input_data)
    else:
        params = {'task': '向pdf写入“你好，欢迎使用pdf”', 'files': []}
    
    result = main(params)
    print(result)
