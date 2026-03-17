import json
import sys
import os
import shutil
from pathlib import Path
import mimetypes

backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))
from config import get_settings
sets = get_settings()
base_url = sets.SERVER_URL
mimetypes.init()

IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg', '.ico'}
VIDEO_EXTS = {'.mp4', '.webm', '.avi', '.mov', '.mkv', '.flv', '.wmv'}
AUDIO_EXTS = {'.mp3', '.wav', '.ogg', '.flac', '.aac', '.m4a', '.wma'}

def get_file_type(file_path: str) -> str:
    ext = Path(file_path).suffix.lower()
    if ext in IMAGE_EXTS:
        return "image"
    elif ext in VIDEO_EXTS:
        return "video"
    elif ext in AUDIO_EXTS:
        return "audio"
    else:
        return "other"

try:
    from agent import get_file_url
except ImportError as e:
    def get_file_url(file_path: str) -> str:
        if not file_path:
            return ""
        if file_path.startswith('http'):
            return file_path
        
        settings = get_settings()
        base_url = settings.SERVER_URL
        
        backend_dir = Path(__file__).resolve().parent.parent
        abs_path = os.path.abspath(file_path).replace('\\', '/')
        
        for base in [backend_dir, backend_dir / "ai_tools", backend_dir / "outputs"]:
            try:
                rel_path = Path(abs_path).relative_to(base)
                return f"{base_url}/api/file?path={rel_path}"
            except ValueError:
                continue
        
        return f"{base_url}/api/file?path={abs_path}"


def is_relative_path(path: str) -> bool:
    path_obj = Path(path)
    return not path_obj.is_absolute()


def copy_to_outputs(file_path: str, outputs_dir: str) -> str:
    src = Path(file_path)
    if not src.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")
    
    outputs_path = Path(outputs_dir)
    outputs_path.mkdir(parents=True, exist_ok=True)
    
    dest = outputs_path / src.name
    if src.is_file():
        shutil.copy2(src, dest)
    elif src.is_dir():
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
    
    return str(dest)


def main(params: dict) -> dict:
    task = params.get("task", "")
    file_path = params.get("file_path", "")
    files = params.get("files", [])
    
    if task and not file_path and not files:
        import re
        windows_path = re.search(r'([A-Za-z]:[\\\/][^\s\']+)', task)
        if windows_path:
            file_path = windows_path.group(1).strip()
    
    if not file_path and not files:
        return {
            "success": False,
            "output": None,
            "files": [],
            "useai": False,
            "error": "未提供文件路径"
        }
    
    outputs_dir = str(backend_dir / "outputs")
    
    results = []
    output_files = []
    processed_paths = set()
    
    if file_path:
        files = [{"path": file_path}]
    
    for f in files:
        path = f.get("path", "")
        name = f.get("name", Path(path).name)
        if not path or path in processed_paths:
            continue
        processed_paths.add(path)
            
        try:
            if is_relative_path(path):
                url = get_file_url(path)
                file_type = get_file_type(path)
                results.append({
                    "path": path,
                    "url": url,
                    "file_type": file_type,
                    "copied": False
                })
                output_files.append({
                    "name": name,
                    "path": path,
                    "url": url
                })
            else:
                new_path = copy_to_outputs(path, outputs_dir)
                url = get_file_url(new_path)
                file_type = get_file_type(new_path)
                results.append({
                    "original_path": path,
                    "path": new_path,
                    "url": url,
                    "file_type": file_type,
                    "copied": True
                })
                output_files.append({
                    "name": name,
                    "path": new_path,
                    "url": url
                })
        except Exception as e:
            results.append({
                "path": path,
                "error": str(e),
                "success": False
            })
    
    if not results:
        return {
            "success": False,
            "output": None,
            "files": [],
            "useai": False,
            "error": "没有有效的文件"
        }
    
    has_error = any(r.get("error") for r in results)
    
    output_parts = []
    for r in results:
        if r.get("error"):
            output_parts.append(r.get("error"))
        else:
            file_type = r.get("file_type", "other")
            url = r.get("url", "")
            if file_type == "image":
                output_parts.append(f"![image]({url})")
            elif file_type == "video":
                output_parts.append(f"[video]({url})")
            elif file_type == "audio":
                output_parts.append(f"[audio]({url})")
            else:
                output_parts.append(url)
    
    return {
        "success": not has_error,
        "output": "\n".join(output_parts),
        "files": output_files,
        "useai": False,
        "error": None
    }


if __name__ == '__main__':
   
    input_data = sys.stdin.read()
    if input_data.strip():
        params = json.loads(input_data)
    else:
        params = {'file_path': ''}
    
    result = main(params)
    print(json.dumps(result, ensure_ascii=False))