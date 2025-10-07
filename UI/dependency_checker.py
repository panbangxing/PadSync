# -*- coding: utf-8 -*-
# File: UI/dependency_checker.py
"""统一依赖检测和修复 - 静默安装版本"""

import tkinter as tk
import subprocess
import os
import sys
from typing import Optional, Tuple, Callable
import shutil
from utils.dependency_config import DependencyConfig


# ==================== 统一检测入口 ====================

def check_and_fix_all_dependencies(parent, status_callback: Optional[Callable]=None) -> bool:
    """
    统一检测和修复所有依赖（主窗口显示后调用）
    
    Args:
        parent: 父窗口
        status_callback: 状态回调函数 callback(log_type, message)
                        log_type: "success" | "error" | "warning" | "info"
        
    Returns:
        True: 所有依赖OK，可以启动虚拟手柄
        False: 有依赖问题，开始按钮将被禁用
    """
    checker = DependencyChecker(parent, status_callback)
    return checker.run_check()


# ==================== 依赖检测器 ====================

class DependencyChecker:
    """依赖检测器 - 完全静默安装"""
    
    def __init__(self, parent, status_callback: Optional[Callable]=None):
        self.parent = parent
        self.dep_config = DependencyConfig()  # 使用独立的依赖配置
        self.status_callback = status_callback
        
    def _log(self, log_type: str, message: str):
        """发送日志"""
        print(f"[{log_type}] {message}")
        if self.status_callback:
            self.status_callback(log_type, message)
    
    def run_check(self) -> bool:
        """执行检测"""
        self._log("info", "读取依赖配置...")
        
        # 读取配置状态
        dep_status = self.config_mgr.get_dependency_status()
        dll_ok = dep_status.get('ViGEmClient.dll', False)
        driver_ok = dep_status.get('ViGEmBus_driver', False)
        
        # 如果配置显示都OK，先验证一下
        if dll_ok and driver_ok:
            self._log("info", "配置显示依赖已就绪，正在验证...")
            
            error_type, _, _ = self._try_create_gamepad()
            if error_type == "success":
                self._log("success", "✓ 依赖验证通过")
                self._log("success", "✓ ViGEmClient.dll 已就绪")
                self._log("success", "✓ ViGEmBus 驱动已就绪")
                return True
            else:
                self._log("warning", "配置与实际状态不符，重新检测...")
                dll_ok = False
                driver_ok = False
        
        # 需要检测或修复
        needs_fix = []
        
        # 检测 DLL
        if not dll_ok:
            self._log("info", "检测 ViGEmClient.dll...")
            if self._check_dll():
                self._log("success", "✓ ViGEmClient.dll 已就绪")
                dll_ok = True
            else:
                self._log("warning", "✗ ViGEmClient.dll 缺失")
                needs_fix.append('dll')
        else:
            self._log("success", "✓ ViGEmClient.dll 已就绪")
        
        # 检测驱动
        if not driver_ok:
            self._log("info", "检测 ViGEmBus 驱动...")
            if self._check_driver():
                self._log("success", "✓ ViGEmBus 驱动已就绪")
                driver_ok = True
            else:
                self._log("warning", "✗ ViGEmBus 驱动未安装")
                needs_fix.append('driver')
        else:
            self._log("success", "✓ ViGEmBus 驱动已就绪")
        
        # 如果都OK，保存配置
        if dll_ok and driver_ok:
            self.config_mgr.set_dependency_status(True, True)
            self._log("success", "✓ 依赖检测完成，虚拟手柄功能可用")
            return True
        
        # 需要修复
        self._log("warning", f"检测到 {len(needs_fix)} 个依赖问题，开始修复...")
        
        # 精确修复（静默）
        fixed_something = False
        
        for item in needs_fix:
            if item == 'dll':
                if self._fix_dll():
                    dll_ok = True
                    fixed_something = True
                else:
                    self._log("error", "✗ DLL 修复失败")
                    self.config_mgr.set_dependency_status(False, driver_ok)
                    return False
                
            elif item == 'driver':
                if self._fix_driver():
                    driver_ok = True
                    fixed_something = True
                else:
                    self._log("error", "✗ 驱动安装失败")
                    self.config_mgr.set_dependency_status(dll_ok, False)
                    return False
        
        # 修复完成，保存配置
        self.config_mgr.set_dependency_status(dll_ok, driver_ok)
        self._log("success", "✓ 所有依赖修复完成")
        
        # 如果修复了任何东西，弹出重启对话框
        if fixed_something:
            self._show_restart_dialog()
        
        return True
    
    def _try_create_gamepad(self) -> Tuple[str, str, str]:
        """
        尝试创建虚拟手柄，返回错误类型
        
        Returns:
            (error_type, error_msg, error_detail)
        """
        try:
            import vgamepad
            test_pad = vgamepad.VX360Gamepad()
            test_pad.reset()
            test_pad.update()
            del test_pad
            return "success", "", ""
            
        except ImportError as e:
            return "missing_vgamepad", "vgamepad 库未安装", str(e)
            
        except Exception as e:
            error_msg = str(e).lower()
            
            if "vigemclient.dll" in error_msg or "could not find module" in error_msg:
                return "missing_dll", "ViGEmClient.dll 缺失", str(e)
            elif "vigem" in error_msg or "driver" in error_msg or "target" in error_msg:
                return "missing_driver", "ViGEmBus 驱动未安装", str(e)
            else:
                return "unknown", "未知错误", str(e)
    
    def _check_dll(self) -> bool:
        """检查 DLL 是否存在且可用"""
        error_type, _, _ = self._try_create_gamepad()
        return error_type != "missing_dll"
    
    def _check_driver(self) -> bool:
        """检查驱动是否安装且正常"""
        error_type, _, _ = self._try_create_gamepad()
        return error_type == "success"
    
    def _fix_dll(self) -> bool:
        """修复 DLL（静默复制）"""
        self._log("info", "正在复制 ViGEmClient.dll 到系统目录...")
        
        dll_source = self._get_packaged_dll_path()
        
        if not dll_source or not os.path.exists(dll_source):
            self._log("error", f"✗ 找不到 DLL 文件: {dll_source}")
            return False
        
        dll_target = self._get_dll_install_path()
        
        try:
            shutil.copy2(dll_source, dll_target)
            self._log("success", "✓ ViGEmClient.dll 修复成功")
            return True
        except Exception as e:
            self._log("error", f"✗ DLL 复制失败: {str(e)}")
            self._log("info", "提示: 请以管理员身份运行程序")
            return False
    
    def _fix_driver(self) -> bool:
        """修复驱动（静默安装）"""
        self._log("info", "正在安装 ViGEmBus 驱动...")
        
        msi_path = self._get_packaged_msi_path()
        
        if not msi_path or not os.path.exists(msi_path):
            self._log("error", "✗ 找不到驱动安装文件")
            return False
        
        try:
            # 静默安装驱动
            self._log("info", "执行驱动安装程序（静默模式）...")
            
            process = subprocess.Popen(
                ['msiexec', '/i', msi_path, '/qn', '/norestart'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            # 等待安装完成
            process.wait()
            
            if process.returncode == 0:
                self._log("success", "✓ ViGEmBus 驱动安装成功")
                return True
            else:
                self._log("error", f"✗ 驱动安装失败 (错误代码: {process.returncode})")
                self._log("info", "提示: 请以管理员身份运行程序")
                return False
                
        except Exception as e:
            self._log("error", f"✗ 驱动安装失败: {str(e)}")
            self._log("info", "提示: 请以管理员身份运行程序")
            return False
    
    def _get_packaged_msi_path(self) -> Optional[str]:
        """获取打包的 MSI 文件路径"""
        if getattr(sys, 'frozen', False):
            base_path = os.path.dirname(sys.executable)
        else:
            base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        return os.path.join(base_path, 'app', 'vendors', 'ViGEmBusSetup_x64.msi')
    
    def _get_packaged_dll_path(self) -> Optional[str]:
        """获取打包的 DLL 文件路径"""
        if getattr(sys, 'frozen', False):
            base_path = os.path.dirname(sys.executable)
        else:
            base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        return os.path.join(base_path, 'app', 'vendors', 'ViGEmClient.dll')
    
    def _get_dll_install_path(self) -> str:
        """获取 DLL 的安装目标路径"""
        return os.path.join(os.environ.get('SystemRoot', 'C:\\Windows'), 'System32', 'ViGEmClient.dll')
    
    def _show_restart_dialog(self):
        """显示重启对话框（唯一的对话框）"""
        RestartDialog(self.parent, self._log)


# ==================== 重启对话框（唯一对话框）====================

class RestartDialog:
    """重启对话框 - 依赖安装成功后的唯一弹窗"""
    
    def __init__(self, parent, log_callback: Optional[Callable]=None):
        self.log_callback = log_callback
        
        if self.log_callback:
            self.log_callback("info", "依赖安装完成，准备重启程序...")
        
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("安装完成")
        self.dialog.geometry("400x200")
        self.dialog.resizable(False, False)
        self.dialog.configure(bg='#1e1e1e')
        
        # 设置为模态
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # 居中
        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() - 400) // 2
        y = (self.dialog.winfo_screenheight() - 200) // 2
        self.dialog.geometry(f"+{x}+{y}")
        
        # 禁止关闭
        self.dialog.protocol("WM_DELETE_WINDOW", lambda: None)
        
        self.create_widgets()
        self.countdown = 5
        self.start_countdown()
    
    def create_widgets(self):
        """创建界面"""
        main_frame = tk.Frame(self.dialog, bg='#1e1e1e')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # 标题
        title_label = tk.Label(
            main_frame,
            text="✓ 依赖安装完成",
            bg='#1e1e1e',
            fg='#66BB6A',
            font=('Microsoft YaHei UI', 18, 'bold')
        )
        title_label.pack(pady=(10, 20))
        
        # 说明
        info_label = tk.Label(
            main_frame,
            text="为使驱动生效，需要重启程序。\n\n请点击下方按钮关闭程序，然后重新启动。",
            bg='#1e1e1e',
            fg='#cccccc',
            font=('Microsoft YaHei UI', 10),
            justify=tk.CENTER
        )
        info_label.pack(pady=(0, 20))
        
        # 按钮
        self.close_btn = tk.Button(
            main_frame,
            text="关闭程序 (5)",
            bg='#4CAF50',
            fg='white',
            font=('Microsoft YaHei UI', 11, 'bold'),
            relief=tk.FLAT,
            cursor='hand2',
            width=20,
            height=2,
            command=self.close_program
        )
        self.close_btn.pack()
    
    def start_countdown(self):
        """倒计时"""
        if self.countdown > 0:
            self.close_btn.config(text=f"关闭程序 ({self.countdown})")
            self.countdown -= 1
            self.dialog.after(1000, self.start_countdown)
        else:
            self.close_program()
    
    def close_program(self):
        """关闭程序"""
        if self.log_callback:
            self.log_callback("info", "程序即将关闭，请手动重启")
        
        try:
            self.dialog.destroy()
            root = self.dialog
            while root.master:
                root = root.master
            root.quit()
            sys.exit(0)
        except:
            sys.exit(0)