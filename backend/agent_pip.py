import asyncio
import sys
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)


class AgentPip:
    def __init__(self):
        pass
    
    async def install_package(
        self,
        package_name: str,
        timeout: int = 300
    ) -> Dict[str, Any]:
        try:
            python_exe = sys.executable
            logger.info(f"[Pip安装] 使用Python环境: {python_exe}")
            logger.info(f"[Pip安装] 安装包: {package_name}")
            
            process = await asyncio.create_subprocess_exec(
                python_exe, "-m", "pip", "install", package_name,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout
                )
                
                output = stdout.decode('utf-8', errors='ignore')
                error = stderr.decode('utf-8', errors='ignore')
                
                success = process.returncode == 0
                
                logger.info(f"[Pip安装] 结果: {'成功' if success else '失败'}")
                
                return {
                    "success": success,
                    "package": package_name,
                    "output": output,
                    "error": error if error else None,
                    "return_code": process.returncode
                }
                
            except asyncio.TimeoutError:
                process.kill()
                logger.error(f"[Pip安装] 安装超时（{timeout}秒）")
                return {
                    "success": False,
                    "package": package_name,
                    "error": f"安装超时（{timeout}秒）"
                }
                
        except Exception as e:
            logger.error(f"[Pip安装] 异常: {e}")
            return {
                "success": False,
                "package": package_name,
                "error": str(e)
            }
    
    async def uninstall_package(
        self,
        package_name: str,
        timeout: int = 300
    ) -> Dict[str, Any]:
        try:
            python_exe = sys.executable
            logger.info(f"[Pip卸载] 使用Python环境: {python_exe}")
            logger.info(f"[Pip卸载] 卸载包: {package_name}")
            
            process = await asyncio.create_subprocess_exec(
                python_exe, "-m", "pip", "uninstall", "-y", package_name,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout
                )
                
                output = stdout.decode('utf-8', errors='ignore')
                error = stderr.decode('utf-8', errors='ignore')
                
                success = process.returncode == 0
                
                logger.info(f"[Pip卸载] 结果: {'成功' if success else '失败'}")
                
                return {
                    "success": success,
                    "package": package_name,
                    "output": output,
                    "error": error if error else None,
                    "return_code": process.returncode
                }
                
            except asyncio.TimeoutError:
                process.kill()
                logger.error(f"[Pip卸载] 卸载超时（{timeout}秒）")
                return {
                    "success": False,
                    "package": package_name,
                    "error": f"卸载超时（{timeout}秒）"
                }
                
        except Exception as e:
            logger.error(f"[Pip卸载] 异常: {e}")
            return {
                "success": False,
                "package": package_name,
                "error": str(e)
            }
    
    async def list_packages(self) -> Dict[str, Any]:
        try:
            python_exe = sys.executable
            logger.info(f"[Pip列表] 获取已安装包列表")
            
            process = await asyncio.create_subprocess_exec(
                python_exe, "-m", "pip", "list",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            output = stdout.decode('utf-8', errors='ignore')
            error = stderr.decode('utf-8', errors='ignore')
            
            success = process.returncode == 0
            
            packages = []
            if success:
                for line in output.strip().split('\n')[2:]:
                    if line:
                        parts = line.split()
                        if len(parts) >= 2:
                            packages.append({
                                "name": parts[0],
                                "version": parts[1]
                            })
            
            return {
                "success": True,
                "packages": packages,
                "count": len(packages)
            }
            
        except Exception as e:
            logger.error(f"[Pip列表] 异常: {e}")
            return {
                "success": False,
                "error": str(e)
            }


agent_pip = AgentPip()


def install_pip_package(package_name: str, timeout: int = 300) -> Dict[str, Any]:
    """同步包装函数，供外部调用"""
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(agent_pip.install_package(package_name, timeout))


def uninstall_pip_package(package_name: str, timeout: int = 300) -> Dict[str, Any]:
    """同步包装函数，供外部调用"""
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(agent_pip.uninstall_package(package_name, timeout))
