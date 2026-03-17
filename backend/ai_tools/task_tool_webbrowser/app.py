import json
import asyncio
import sys
import os
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))

try:
    from agent_webbrowser import AgentWebBrowser
except ImportError as e:
    print(f"Import error: {e}", file=sys.stderr)
    print(f"Backend dir: {backend_dir}", file=sys.stderr)
    raise


async def main(params: dict) -> dict:
    task = params.get("task", "")
    url = params.get("url", "")
    action = params.get("action", "")
    
    if not task and not url:
        return {"success": False, "error": "未提供任务描述"}
    
    browser = AgentWebBrowser()
    result = {"success": False, "output": "", "error": None}
    
    try:
        if action == "screenshot" or "截图" in task:
            target_url = url or _extract_url(task)
            full_page = params.get("full_page", False)
            
            if target_url:
                nav_result = await browser.navigate(target_url)
                if not nav_result.get("success"):
                    return {"success": False, "error": f"导航失败: {nav_result.get('error')}"}
            
            screenshot_result = await browser.screenshot(full_page=full_page)
            if screenshot_result.get("success"):
                result = {
                    "success": True,
                    "output": f"截图已保存: {screenshot_result.get('path')}",
                    "path": screenshot_result.get("path"),
                    "base64": screenshot_result.get("base64", "")[:100] + "..."
                }
            else:
                result = {"success": False, "error": screenshot_result.get("error")}
        
        # 打开网页
        elif "打开" in task or "访问" in task or "导航" in task:
            url = _extract_url(task)
            if url:
                nav_result = await browser.navigate(url)
                if nav_result.get("success"):
                    result = {
                        "success": True,
                        "output": f"已打开: {nav_result.get('title', nav_result.get('url'))}",
                        "url": nav_result.get("url"),
                        "title": nav_result.get("title")
                    }
                else:
                    result = {"success": False, "error": f"导航失败: {nav_result.get('error')}"}
            else:
                result = {"success": False, "error": "未找到URL"}
        
        # 截图
        elif "截图" in task:
            url = _extract_url(task)
            full_page = "全屏" in task or "full" in task.lower()
            
            if url:
                nav_result = await browser.navigate(url)
                if not nav_result.get("success"):
                    return {"success": False, "error": f"导航失败: {nav_result.get('error')}"}
            
            screenshot_result = await browser.screenshot(full_page=full_page)
            if screenshot_result.get("success"):
                result = {
                    "success": True,
                    "output": f"截图已保存: {screenshot_result.get('path')}",
                    "path": screenshot_result.get("path"),
                    "base64": screenshot_result.get("base64", "")[:100] + "..."
                }
            else:
                result = {"success": False, "error": screenshot_result.get("error")}
        
        # 点击
        elif "点击" in task:
            selector = _extract_selector(task)
            if selector:
                click_result = await browser.click(selector)
                if click_result.get("success"):
                    result = {"success": True, "output": f"已点击: {selector}"}
                else:
                    result = {"success": False, "error": click_result.get("error")}
            else:
                result = {"success": False, "error": "未找到点击目标"}
        
        # 输入
        elif "输入" in task or "填写" in task:
            selector, value = _extract_input(task)
            if selector and value:
                fill_result = await browser.fill(selector, value)
                if fill_result.get("success"):
                    result = {"success": True, "output": f"已输入: {value[:20]}..."}
                else:
                    result = {"success": False, "error": fill_result.get("error")}
            else:
                result = {"success": False, "error": "未找到输入框或值"}
        
        # 滚动
        elif "滚动" in task:
            if "顶部" in task:
                result = await browser.scroll_to_top()
            elif "底部" in task:
                result = await browser.scroll_to_bottom()
            else:
                result = await browser.scroll()
            if result.get("success"):
                result["output"] = "滚动完成"
        
        # 获取页面信息
        elif "获取标题" in task or "获取页面标题" in task:
            info = await browser.get_page_info()
            if info.get("success"):
                result = {"success": True, "output": info.get("title", "")}
            else:
                result = info
        
        # 获取网页内容
        elif "获取网页" in task or "获取页面" in task:
            html_result = await browser.get_html()
            if html_result.get("success"):
                result = {"success": True, "output": html_result.get("html", "")[:500]}
            else:
                result = html_result
        
        # 后退
        elif "后退" in task or "back" in task.lower():
            result = await browser.back()
            if result.get("success"):
                result["output"] = f"已后退: {result.get('url')}"
        
        # 前进
        elif "前进" in task or "forward" in task.lower():
            result = await browser.forward()
            if result.get("success"):
                result["output"] = f"已前进: {result.get('url')}"
        
        # 刷新
        elif "刷新" in task or "reload" in task.lower():
            result = await browser.reload()
            if result.get("success"):
                result["output"] = "已刷新"
        
        else:
            # 默认尝试作为URL处理
            url = _extract_url(task)
            if url:
                nav_result = await browser.navigate(url)
                if nav_result.get("success"):
                    result = {
                        "success": True,
                        "output": f"已打开: {nav_result.get('title', nav_result.get('url'))}",
                        "title": nav_result.get("title")
                    }
                else:
                    result = {"success": False, "error": nav_result.get("error")}
            else:
                result = {"success": False, "error": f"不支持的操作: {task}"}
                
    except Exception as e:
        result = {"success": False, "error": str(e)}
    finally:
        await browser.close()
    
    return result


def _extract_url(text: str) -> str:
    import re
    urls = re.findall(r'https?://[^\s<>"{}|\\^`\[\]]+', text)
    if urls:
        return urls[0]
    match = re.search(r'(https?://[^\s]+)', text)
    if match:
        return match.group(1)
    return None


def _extract_selector(text: str) -> str:
    import re
    patterns = [
        (r'#([a-zA-Z0-9_-]+)', lambda m: f"#{m.group(1)}"),
        (r'\.([a-zA-Z0-9_-]+)', lambda m: f".{m.group(1)}"),
    ]
    for pattern, converter in patterns:
        match = re.search(pattern, text)
        if match:
            return converter(match)
    words = text.split()
    for word in words:
        if len(word) > 2 and word not in ["点击", "按钮", "链接", "元素"]:
            return f"[data-testid='{word}']"
    return None


def _extract_input(text: str) -> tuple:
    import re
    pattern = r'在(.+?)输入(.+)'
    match = re.search(pattern, text)
    if match:
        selector = _extract_selector(match.group(1))
        value = match.group(2).strip()
        return selector or "[contenteditable], input, textarea", value
    return None, None


if __name__ == '__main__':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    
    input_data = sys.stdin.read()
    if input_data.strip():
        params = json.loads(input_data)
    else:
        params = {'task': '打开 https://www.baidu.com'}
    
    result = asyncio.run(main(params))
    output_json = json.dumps(result, ensure_ascii=False)
    sys.stdout.write(output_json)
