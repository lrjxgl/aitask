import asyncio
import json
import base64
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime


class AgentWebBrowser:
    def __init__(self, outputs_dir: str = None):
        if outputs_dir is None:
            outputs_dir = Path(__file__).parent / "outputs"
        self.outputs_dir = Path(outputs_dir)
        self.outputs_dir.mkdir(exist_ok=True)
        self.browser = None
        self.context = None
        self.page = None
        self.playwright = None

    async def _ensure_browser(self):
        if self.browser is None:
            from playwright.async_api import async_playwright
            self.playwright = await async_playwright().start()
            self.browser = await self.playwright.chromium.launch(headless=True)
            self.context = await self.browser.new_context(
                viewport={"width": 1920, "height": 1080},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
            self.page = await self.context.new_page()
        return self.page

    async def close(self):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        self.browser = None
        self.context = None
        self.page = None
        self.playwright = None

    async def navigate(self, url: str, wait_until: str = "load") -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            response = await page.goto(url, wait_until=wait_until)
            title = await page.title()
            
            return {
                "success": True,
                "url": page.url,
                "title": title,
                "status": response.status if response else None
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    async def screenshot(self, path: str = None, full_page: bool = False, 
                        selector: str = None, img_type: str = "png") -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            if path is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                path = str(self.outputs_dir / f"screenshot_{timestamp}.{img_type}")
            
            screenshot_options = {"full_page": full_page}
            if img_type in ["jpeg", "jpg"]:
                screenshot_options["type"] = "jpeg"
            
            if selector:
                element = await page.query_selector(selector)
                if element:
                    await element.screenshot(path=path, **screenshot_options)
                else:
                    return {"success": False, "error": f"元素 {selector} 未找到"}
            else:
                await page.screenshot(path=path, **screenshot_options)
            
            with open(path, "rb") as f:
                base64_img = base64.b64encode(f.read()).decode()
            
            return {
                "success": True,
                "path": path,
                "base64": base64_img
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    async def click(self, selector: str, timeout: int = 30000) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.click(selector, timeout=timeout)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def double_click(self, selector: str, timeout: int = 30000) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.dblclick(selector, timeout=timeout)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def right_click(self, selector: str, timeout: int = 30000) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.click(selector, button="right", timeout=timeout)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def hover(self, selector: str, timeout: int = 30000) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.hover(selector, timeout=timeout)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def fill(self, selector: str, value: str, timeout: int = 30000) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.fill(selector, value, timeout=timeout)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def type_text(self, selector: str, text: str, delay: int = 100, 
                       timeout: int = 30000) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.type(selector, text, delay=delay, timeout=timeout)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def press_key(self, selector: str, key: str, timeout: int = 30000) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.press(selector, key, timeout=timeout)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def scroll(self, x: int = 0, y: int = 500, selector: str = None) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            if selector:
                await page.evaluate(f'''
                    document.querySelector('{selector}').scrollTop += {y};
                ''')
            else:
                await page.mouse.wheel(x, y)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def scroll_to_top(self) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.evaluate("window.scrollTo(0, 0)")
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def scroll_to_bottom(self) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_text(self, selector: str, timeout: int = 30000) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            text = await page.text_content(selector, timeout=timeout)
            return {"success": True, "text": text}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_html(self, selector: str = None, outer: bool = True) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            if selector:
                element = await page.query_selector(selector)
                if element:
                    html = await element.inner_html() if not outer else await element.evaluate("el => el.outerHTML")
                else:
                    return {"success": False, "error": f"元素 {selector} 未找到"}
            else:
                html = await page.content()
            return {"success": True, "html": html}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_attribute(self, selector: str, attribute: str, 
                           timeout: int = 30000) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            value = await page.get_attribute(selector, attribute, timeout=timeout)
            return {"success": True, "value": value}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def wait_for_selector(self, selector: str, timeout: int = 30000,
                                 state: str = "visible") -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.wait_for_selector(selector, timeout=timeout, state=state)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def wait_for_load(self, state: str = "load", timeout: int = 60000) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.wait_for_load_state(state, timeout=timeout)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def evaluate(self, script: str) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            result = await page.evaluate(script)
            return {"success": True, "result": result}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_cookies(self) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            cookies = await self.context.cookies()
            return {"success": True, "cookies": cookies}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def set_cookies(self, cookies: List[Dict[str, Any]]) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await self.context.add_cookies(cookies)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def clear_cookies(self) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await self.context.clear_cookies()
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_page_info(self) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            return {
                "success": True,
                "url": page.url,
                "title": await page.title(),
                "viewport": self.context.viewport_size
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def back(self) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.go_back()
            return {"success": True, "url": page.url}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def forward(self) -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.go_forward()
            return {"success": True, "url": page.url}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def reload(self, wait_until: str = "load") -> Dict[str, Any]:
        page = await self._ensure_browser()
        try:
            await page.reload(wait_until=wait_until)
            return {"success": True, "url": page.url}
        except Exception as e:
            return {"success": False, "error": str(e)}


async def main(params: Dict[str, Any]) -> Dict[str, Any]:
    task = params.get("task", "")
    files = params.get("files", [])
    
    browser = AgentWebBrowser()
    result = {"success": False, "output": "", "error": None}
    
    try:
        if "截图" in task or "screenshot" in task.lower():
            url = _extract_url(task)
            full_page = "全屏" in task or "full" in task.lower()
            
            if url:
                nav_result = await browser.navigate(url)
                if not nav_result.get("success"):
                    return {"success": False, "error": f"导航失败: {nav_result.get('error')}"}
            
            screenshot_result = await browser.screenshot(full_page=full_page)
            result = screenshot_result
            
        elif "打开" in task or "访问" in task or "navigate" in task.lower():
            url = _extract_url(task)
            if url:
                nav_result = await browser.navigate(url)
                result = nav_result
                if nav_result.get("success"):
                    result["output"] = f"已打开: {nav_result.get('title', nav_result.get('url'))}"
            else:
                result = {"success": False, "error": "未找到URL"}
                
        elif "点击" in task:
            selector = _extract_selector(task)
            if selector:
                click_result = await browser.click(selector)
                result = click_result
                if click_result.get("success"):
                    result["output"] = f"已点击: {selector}"
            else:
                result = {"success": False, "error": "未找到点击目标"}
                
        elif "输入" in task or "填写" in task:
            selector, value = _extract_input(task)
            if selector and value:
                fill_result = await browser.fill(selector, value)
                result = fill_result
                if fill_result.get("success"):
                    result["output"] = f"已输入: {value[:20]}..."
            else:
                result = {"success": False, "error": "未找到输入框或值"}
                
        elif "滚动" in task:
            if "顶部" in task:
                result = await browser.scroll_to_top()
            elif "底部" in task:
                result = await browser.scroll_to_bottom()
            else:
                result = await browser.scroll()
            if result.get("success"):
                result["output"] = "滚动完成"
                
        elif "获取网页" in task or "获取页面" in task:
            html_result = await browser.get_html()
            result = html_result
            if html_result.get("success"):
                result["output"] = html_result.get("html", "")[:500]
                
        elif "获取标题" in task or "获取页面标题" in task:
            info = await browser.get_page_info()
            result = info
            if info.get("success"):
                result["output"] = info.get("title", "")
                
        else:
            result = {"success": False, "error": f"不支持的操作: {task}"}
            
    except Exception as e:
        result = {"success": False, "error": str(e)}
    finally:
        await browser.close()
    
    return result


def _extract_url(text: str) -> Optional[str]:
    import re
    urls = re.findall(r'https?://[^\s<>"{}|\\^`\[\]]+', text)
    if urls:
        return urls[0]
    if "http" in text.lower():
        match = re.search(r'(https?://[^\s]+)', text)
        if match:
            return match.group(1)
    return None


def _extract_selector(text: str) -> Optional[str]:
    import re
    patterns = [
        r'#([a-zA-Z0-9_-]+)',
        r'\.([a-zA-Z0-9_-]+)',
        r'\[([^\]]+)\]',
        r'<([a-zA-Z0-9]+)[^>]*>'
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            selector = match.group(0)
            if pattern == r'#([a-zA-Z0-9_-]+)':
                return f"#{match.group(1)}"
            elif pattern == r'\.([a-zA-Z0-9_-]+)':
                return f".{match.group(1)}"
            return selector
    words = text.split()
    for word in words:
        if len(word) > 2 and word not in ["点击", "点击元素", "点击按钮"]:
            return f"[data-testid='{word}']"
    return None


def _extract_input(text: str) -> tuple:
    import re
    pattern = r'在(.+?)输入(.+)'
    match = re.search(pattern, text)
    if match:
        selector = _extract_selector(match.group(1))
        value = match.group(2).strip()
        return selector, value
    
    patterns = [
        r'输入[:：]\s*(.+)',
        r'填写[:：]\s*(.+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return "[contenteditable], input, textarea", match.group(1).strip()
    
    return None, None


if __name__ == '__main__':
    import sys
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    
    input_data = sys.stdin.read()
    if input_data.strip():
        params = json.loads(input_data)
    else:
        params = {'task': '打开 https://www.baidu.com', 'files': []}
    
    result = asyncio.run(main(params))
    output_json = json.dumps(result, ensure_ascii=False)
    sys.stdout.write(output_json)
