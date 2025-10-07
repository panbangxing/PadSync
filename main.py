#!/usr/bin/env python
# -*- coding: utf-8 -*-
# File: main.py
"""PadSync 主入口 - 窗口显示后检测依赖"""

import sys
import tkinter as tk
from vigem_loader import ensure_vigem
ensure_vigem()
from UI.windows_ui import PadSyncApp
from utils.config_manager import ConfigManager
from UI.dialogs import ActivationDialog

class LogRedirector:
    """日志重定向器 - 将 print 输出重定向到 UI 日志框"""

    def __init__(self, app=None, original_stdout=None):
        self.app = app
        if original_stdout is not None:
            self.terminal = original_stdout
        else:
            self.terminal = sys.stdout
        self.log_buffer = []

    def write(self, message):
        """写入日志"""
        if not message or message.strip() == '':
            return

        self.terminal.write(message)
        self.terminal.flush()

        if self.app is not None:
            try:
                clean_message = message.rstrip('\n')
                if clean_message:
                    self.app.add_log('info', clean_message)
            except Exception as e:
                self.terminal.write(f"日志写入UI失败: {e}\n")
        else:
            self.log_buffer.append(message.rstrip('\n'))

    def flush(self):
        """刷新缓冲区"""
        self.terminal.flush()

    def set_app(self, app):
        """设置 app 引用并输出缓存的日志"""
        self.app = app
        for msg in self.log_buffer:
            if msg:
                try:
                    self.app.add_log('info', msg)
                except:
                    pass
        self.log_buffer.clear()


def main():
    """主函数"""
    print("程序启动...")

    # 创建日志重定向器
    log_redirector = LogRedirector()
    sys.stdout = log_redirector

    # 初始化配置管理器
    config_mgr = ConfigManager()
    print(f"配置已加载，是否激活: {config_mgr.is_activated()}")

    # 检查是否需要激活
    if not config_mgr.is_activated():
        # 创建临时根窗口用于激活对话框
        temp_root = tk.Tk()
        temp_root.geometry("1x1+0+0")
        temp_root.overrideredirect(True)
        temp_root.attributes('-alpha', 0)

        # 显示激活对话框
        dialog = ActivationDialog(temp_root, config_mgr)
        temp_root.wait_window(dialog.dialog)

        # 检查激活是否成功
        if not config_mgr.is_activated():
            print("需要激活")
            temp_root = tk.Tk()
            temp_root.title("激活")
            temp_root.geometry("1x1+0+0")

            dialog = ActivationDialog(temp_root, config_mgr)
            temp_root.wait_window(dialog.dialog)

            if not config_mgr.is_activated():
                print("程序未激活，退出")
                temp_root.destroy()
                sys.exit(0)

            temp_root.destroy()
            print("激活成功，启动主窗口")
    else:
        # 已激活，验证授权
        if not config_mgr.verify_license():
            print("授权验证失败，请重新激活")
            sys.exit(1)

    # 进入主界面
    root = tk.Tk()
    app = PadSyncApp(root, config_mgr, True)

    # 将日志重定向器关联到 app，并开始刷新日志缓冲
    log_redirector.set_app(app)
# 显示窗口并进入消息循环
    root.after(100, app.on_first_shown if hasattr(app, "on_first_shown") else (lambda: None))
    root.mainloop()

if __name__ == "__main__":
    main()
