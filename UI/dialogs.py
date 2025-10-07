# -*- coding: utf-8 -*-
# File: UI/dialogs.py
"""对话框UI"""

import tkinter as tk
from tkinter import scrolledtext, messagebox
import webbrowser
from UI.help import HELP_CONTENT, TAOBAO_LINK, QQ_GROUP_LINK, QQ_PERSONAL_LINK

class ActivationDialog:
    """激活对话框"""
    
    def __init__(self, parent, config_mgr):
        self.config_mgr = config_mgr
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("软件激活")
        self.dialog.geometry("450x300")
        self.dialog.resizable(False, False)
        self.dialog.configure(bg='#1e1e1e')
        
        # 设置为模态
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # 居中显示
        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() - 450) // 2
        y = (self.dialog.winfo_screenheight() - 300) // 2
        self.dialog.geometry(f"+{x}+{y}")
        
        self.create_widgets()
    
    def create_widgets(self):
        """创建界面"""
        main_frame = tk.Frame(self.dialog, bg='#1e1e1e')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=30, pady=20)
        
        # 标题
        tk.Label(main_frame, text="🎮 PadSync 激活",
                bg='#1e1e1e', fg='#ffffff',
                font=('Microsoft YaHei UI', 16, 'bold')).pack(pady=(0, 10))
        
        tk.Label(main_frame, text="请输入您的激活码",
                bg='#1e1e1e', fg='#999999',
                font=('Microsoft YaHei UI', 10)).pack(pady=(0, 20))
        
        # 激活码输入
        input_frame = tk.Frame(main_frame, bg='#1e1e1e')
        input_frame.pack(fill=tk.X, pady=(0, 10))
        
        tk.Label(input_frame, text="激活码:",
                bg='#1e1e1e', fg='#ffffff',
                font=('Microsoft YaHei UI', 10)).pack(anchor=tk.W, pady=(0, 5))
        
        self.code_entry = tk.Entry(input_frame, font=('Consolas', 11),
                                   bg='#2a2a2a', fg='#ffffff',
                                   insertbackground='#ffffff',
                                   relief=tk.FLAT, bd=10)
        self.code_entry.pack(fill=tk.X)
        self.code_entry.focus()
        
        # 提示信息
        tk.Label(main_frame, text="格式: XXX-XXX-XXX",
                bg='#1e1e1e', fg='#666666',
                font=('Microsoft YaHei UI', 9)).pack(anchor=tk.W, pady=(5, 0))
        
        # 状态标签
        self.status_label = tk.Label(main_frame, text="",
                                     bg='#1e1e1e', fg='#FF5555',
                                     font=('Microsoft YaHei UI', 9))
        self.status_label.pack(pady=(10, 0))
        
        # 按钮
        btn_frame = tk.Frame(main_frame, bg='#1e1e1e')
        btn_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(1, 0))
        
        tk.Button(btn_frame, text="激活",
                 bg='#4CAF50', fg='white',
                 font=('Microsoft YaHei UI', 10, 'bold'),
                 relief=tk.FLAT, cursor='hand2',
                 width=15, height=10,
                 command=self.activate).pack(side=tk.LEFT, expand=True, padx=(0, 5))
        
        tk.Button(btn_frame, text="退出",
                 bg='#666666', fg='white',
                 font=('Microsoft YaHei UI', 10, 'bold'),
                 relief=tk.FLAT, cursor='hand2',
                 width=15, height=10,
                 command=self.cancel).pack(side=tk.LEFT, expand=True, padx=(5, 0))
    
    def activate(self):
        """执行激活"""
        code = self.code_entry.get().strip().upper()
        
        if not code:
            self.status_label.configure(text="请输入激活码", fg='#FF5555')
            return
        
        # 验证格式
        import re
        if not re.match(r'^[A-Z]{3}-[A-Z]{3}-[A-Z]{3}$', code):
            self.status_label.configure(text="激活码格式错误", fg='#FF5555')
            return
        
        self.status_label.configure(text="正在激活...", fg='#66BB6A')
        self.dialog.update()
        
        # 调用激活接口
        success, message = self.config_mgr.activate(code)
        
        if success:
            self.status_label.configure(text="激活成功！", fg='#66BB6A')
            self.dialog.after(1000, self.dialog.destroy)
        else:
            self.status_label.configure(text=f"激活失败: {message}", fg='#FF5555')
    
    def cancel(self):
        """取消"""
        self.dialog.destroy()

class HelpWindow:
    """使用说明窗口"""
    
    def __init__(self, parent, colors, width, height, on_close_callback):
        self.on_close_callback = on_close_callback
        self.window = tk.Toplevel(parent)
        self.window.title("使用说明")
        self.window.configure(bg=colors['bg'])
        
        # 计算位置
        main_x = parent.winfo_x()
        main_y = parent.winfo_y()
        main_width = parent.winfo_width()
        help_x = main_x + main_width + 10
        help_y = main_y
        self.window.geometry(f"{width}x{height}+{help_x}+{help_y}")
        self.window.resizable(True, True)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        
        # 创建内容
        content_frame = tk.Frame(self.window, bg=colors['bg'])
        content_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        header = tk.Frame(content_frame, bg=colors['card_bg'], relief=tk.SOLID, borderwidth=1)
        header.pack(fill=tk.X, pady=(0, 10))
        tk.Label(header, text="📖 使用说明", 
                bg=colors['card_bg'], fg=colors['text'],
                font=('Microsoft YaHei UI', 11, 'bold')).pack(pady=10)
        
        text_frame = tk.Frame(content_frame, bg=colors['card_bg'], relief=tk.SOLID, borderwidth=1)
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        help_text = scrolledtext.ScrolledText(text_frame, bg='#1a1a1a', fg='#cccccc',
                                             font=('Microsoft YaHei UI', 9),
                                             relief=tk.FLAT, wrap=tk.WORD, padx=15, pady=15, 
                                             state=tk.DISABLED, cursor='arrow')
        help_text.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        
        help_text.configure(state=tk.NORMAL)
        help_text.insert('1.0', HELP_CONTENT)
        
        # 配置链接标签样式
        help_text.tag_config("link_taobao", foreground="#4a9eff", underline=True)
        help_text.tag_config("link_qq", foreground="#4a9eff", underline=True)
        help_text.tag_config("link_qq_personal", foreground="#4a9eff", underline=True)
        help_text.tag_config("link_hover", foreground="#6bb6ff", underline=True)
        
        # 查找并标记淘宝链接文本
        taobao_text = "[点击前往]"
        start_pos = "1.0"
        while True:
            start_pos = help_text.search(taobao_text, start_pos, tk.END)
            if not start_pos:
                break
            end_pos = f"{start_pos}+{len(taobao_text)}c"
            help_text.tag_add("link_taobao", start_pos, end_pos)
            start_pos = end_pos
        
        # 查找并标记QQ群链接文本
        qq_text = "[7204218]"
        start_pos = "1.0"
        while True:
            start_pos = help_text.search(qq_text, start_pos, tk.END)
            if not start_pos:
                break
            end_pos = f"{start_pos}+{len(qq_text)}c"
            help_text.tag_add("link_qq", start_pos, end_pos)
            start_pos = end_pos
        
        # 查找并标记QQ个人号链接文本
        qq_personal_text = "[11766147]"
        start_pos = "1.0"
        while True:
            start_pos = help_text.search(qq_personal_text, start_pos, tk.END)
            if not start_pos:
                break
            end_pos = f"{start_pos}+{len(qq_personal_text)}c"
            help_text.tag_add("link_qq_personal", start_pos, end_pos)
            start_pos = end_pos
        
        # 绑定链接点击事件
        def open_taobao_link(event):
            webbrowser.open(TAOBAO_LINK)
        
        def open_qq_group_link(event):
            webbrowser.open(QQ_GROUP_LINK)
        
        def open_qq_personal_link(event):
            webbrowser.open(QQ_PERSONAL_LINK)
        
        def on_link_enter(event):
            help_text.config(cursor="hand2")
            # 查找鼠标下的标签
            index = help_text.index(f"@{event.x},{event.y}")
            tags = help_text.tag_names(index)
            if "link_taobao" in tags or "link_qq" in tags or "link_qq_personal" in tags:
                help_text.tag_add("link_hover", f"{index} linestart", f"{index} lineend")
        
        def on_link_leave(event):
            help_text.config(cursor="arrow")
            help_text.tag_remove("link_hover", "1.0", tk.END)
        
        help_text.tag_bind("link_taobao", "<Button-1>", open_taobao_link)
        help_text.tag_bind("link_taobao", "<Enter>", on_link_enter)
        help_text.tag_bind("link_taobao", "<Leave>", on_link_leave)
        
        help_text.tag_bind("link_qq", "<Button-1>", open_qq_group_link)
        help_text.tag_bind("link_qq", "<Enter>", on_link_enter)
        help_text.tag_bind("link_qq", "<Leave>", on_link_leave)
        
        help_text.tag_bind("link_qq_personal", "<Button-1>", open_qq_personal_link)
        help_text.tag_bind("link_qq_personal", "<Enter>", on_link_enter)
        help_text.tag_bind("link_qq_personal", "<Leave>", on_link_leave)
        
        help_text.configure(state=tk.DISABLED)
    
    def close(self):
        """关闭窗口"""
        self.window.destroy()
        if self.on_close_callback:
            self.on_close_callback()
    
    def winfo_exists(self):
        """检查窗口是否存在"""
        try:
            return self.window.winfo_exists()
        except:
            return False
    
    def destroy(self):
        """销毁窗口"""
        self.window.destroy()
