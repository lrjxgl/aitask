import json
import sys
import os
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))


def convert_docx_to_pdf(input_path: str, output_path: str = None) -> dict:
    """
    将 DOCX 文件转换为 PDF

    参数:
        input_path: 输入的 DOCX 文件路径
        output_path: 输出的 PDF 文件路径（可选，默认为同目录同名 .pdf）

    返回:
        包含 success, output, error 的字典
    """
    try:
        from docx2pdf import convert

        input_file = Path(input_path)

        # 检查输入文件是否存在
        if not input_file.exists():
            return {
                'success': False,
                'output': None,
                'files': [],
                'useai': False,
                'error': f'输入文件不存在: {input_path}'
            }

        # 检查文件扩展名
        if input_file.suffix.lower() != '.docx':
            return {
                'success': False,
                'output': None,
                'files': [],
                'useai': False,
                'error': f'不支持的文件格式: {input_file.suffix}，仅支持 .docx 文件'
            }

        # 设置输出路径
        if output_path is None:
            output_file = input_file.with_suffix('.pdf')
        else:
            output_file = Path(output_path)

        # 确保输出目录存在
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # 执行转换
        convert(str(input_file), str(output_file))

        # 检查转换是否成功
        if output_file.exists():
            return {
                'success': True,
                'output': f'转换成功: {output_file.name}',
                'files': [{
                    'name': output_file.name,
                    'path': str(output_file.absolute())
                }],
                'useai': False,
                'error': None
            }
        else:
            return {
                'success': False,
                'output': None,
                'files': [],
                'useai': False,
                'error': '转换失败，输出文件未生成'
            }

    except ImportError:
        return {
            'success': False,
            'output': None,
            'files': [],
            'useai': False,
            'error': '缺少 docx2pdf 库，请安装: pip install docx2pdf'
        }
    except Exception as e:
        return {
            'success': False,
            'output': None,
            'files': [],
            'useai': False,
            'error': f'转换出错: {str(e)}'
        }


def main(params: dict) -> dict:
    """
    DOCX 转 PDF 技能主函数

    参数:
        params: 字典，包含以下键：
            - task: 任务描述
            - files: 附件文件列表，每个文件是 {"name": "文件名", "path": "文件路径"} 的字典

    返回:
        字典，包含：
            - success: bool, True 表示成功
            - output: str, 输出内容
            - files: list, 生成的文件列表
            - useai: bool, 是否需要使用 AI 提取结果
            - error: str or None, 错误信息
    """
    try:
        # 从 params 中获取任务信息和文件列表
        task = params.get('task', '')
        files = params.get('files', [])

        # 检查是否有附件文件
        if not files:
            return {
                'success': False,
                'output': None,
                'files': [],
                'useai': False,
                'error': '请上传 DOCX 文件进行转换'
            }

        # 处理所有附件文件
        results = []
        output_files = []
        has_error = False

        for file_info in files:
            file_path = file_info.get('path', '')
            file_name = file_info.get('name', '')

            if not file_path:
                continue

            # 检查文件扩展名
            if not file_name.lower().endswith('.docx'):
                results.append(f'跳过非 DOCX 文件: {file_name}')
                continue

            # 执行转换
            result = convert_docx_to_pdf(file_path)

            if result['success']:
                results.append(f'✓ {file_name} -> {result["files"][0]["name"]}')
                output_files.extend(result['files'])
            else:
                results.append(f'✗ {file_name}: {result["error"]}')
                has_error = True

        # 返回结果
        if output_files:
            return {
                'success': not has_error,
                'output': '\n'.join(results),
                'files': output_files,
                'useai': False,
                'error': None if not has_error else '部分文件转换失败'
            }
        else:
            return {
                'success': False,
                'output': None,
                'files': [],
                'useai': False,
                'error': '没有成功转换任何文件\n' + '\n'.join(results)
            }

    except Exception as e:
        return {
            'success': False,
            'output': None,
            'files': [],
            'useai': False,
            'error': str(e)
        }


if __name__ == '__main__':
    # 命令行测试入口
    input_data = sys.stdin.read()
    if input_data.strip():
        params = json.loads(input_data)
    else:
        # 默认测试参数
        params = {
            'task': '测试 DOCX 转 PDF',
            'files': []
        }

    result = main(params)
    print(json.dumps(result, ensure_ascii=False))
