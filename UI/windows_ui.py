# -*- coding: utf-8 -*-
# File: UI/windows_ui.py
"""主窗口UI - 优化布局版本"""

import tkinter as tk
from tkinter import scrolledtext, messagebox
from datetime import datetime
from typing import Optional, Dict
from UI.help import HELP_CONTENT
from core.gamepad_detector import get_detector, GamepadInfo
from core.virtual_gamepad_manager import get_manager as get_vgm
from core.input_mapper import InputMapper, MappingMode
from UI.binding_dialog import ValveBindingDialog


class PadSyncApp:
    """PadSync 主窗口"""
    
    def __init__(self, root, config_mgr, dependencies_ok: Optional[bool]):
        """
        初始化主窗口
        
        Args:
            root: Tk 根窗口
            config_mgr: 配置管理器
            dependencies_ok: 依赖检测结果（None=未检测，True=可用，False=不可用）
        """
        self.root = root
        self.config_mgr = config_mgr
        self.dependencies_ok = dependencies_ok  # None 表示未检测
        
        self.root.title("PadSync")
        self.root.resizable(False, False)
        
        # 配置颜色主题
        self.colors = {
            'bg': '#1e1e1e',
            'card_bg': '#2a2a2a',
            'border': '#444',
            'border_enabled': '#66BB6A',
            'border_disabled': '#555',
            'text': '#ffffff',
            'text_secondary': '#999',
            'text_tertiary': '#666',
            'state_running': '#388E3C',
            'state_not_created': '#555',
            'log_success': '#66BB6A',
            'log_warning': '#FF9800',
            'log_error': '#FF5555',
            'log_info': '#999',
            'log_lock': '#66BB6A',
        }
        
        self.root.configure(bg=self.colors['bg'])
        
        # 从配置加载设置
        self.config = self.config_mgr.get_config()
        self.gamepad_count = self.config['gamepad_count']
        self.is_running = False
        self.is_log_expanded = False
        self.help_window = None
        self.gamepad_enabled = self.config_mgr.get_gamepad_enabled()[:self.gamepad_count]
        
        # 初始化状态相关
        self.is_initializing = True  # 标记是否正在初始化
        self.init_dot_count = 0  # 用于 "......" 动画
        
        # 手柄检测相关
        self.gamepad_detector = get_detector()
        self.current_gamepad_info: Optional[GamepadInfo] = None
        self.gamepad_connected = False
        
        # 虚拟手柄管理器
        self.vgm = get_vgm(max_count=6)
        for i in range(6):
            enabled = self.gamepad_enabled[i] if i < len(self.gamepad_enabled) else False
            self.vgm.set_enabled(i, enabled)
        
        # 按键映射引擎
        self.input_mapper = InputMapper(self.vgm, physical_device_id=0)
        self.input_mapper.on_mode_changed = self.on_mapping_mode_changed
        self.input_mapper.on_key_locked = self.on_key_locked
        self.input_mapper.on_valve_progress = self.on_valve_progress
        self.input_mapper.on_lock_progress = self.on_lock_progress
        
        # 从配置加载阀门绑定
        for idx, btn in self.config_mgr.get_valve_bindings().items():
            self.input_mapper.set_valve_binding(idx, btn)
        
        # 当前映射状态
        self.current_mode = MappingMode.SYNC
        self.active_gamepad_index: Optional[int] = None
        self.valve_progress_values: Dict[int, float] = {}
        
        # 计算窗口大小
        self.window_width = self.calculate_window_width(self.gamepad_count)
        self.window_height = 390
        
        # 创建界面
        self.create_widgets()
        self.root.geometry(f"{self.window_width}x{self.window_height}")
        
        # 添加初始日志
        self.add_log('success', '系统初始化完成')
        self.add_log('success', '授权验证通过')
        
        # 开始初始化动画
        self.start_init_animation()
        
        # 初始手柄检测
        self.detect_gamepad_once()
        
        # 启动手柄监听
        self.start_gamepad_monitoring()
        
        # 启动UI更新定时器
        self.start_ui_update_timer()
        
        # 绑定窗口关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def calculate_window_width(self, count):
        """计算窗口宽度"""
        return 350 if count <= 2 else 350 + (count - 2) * 110
    
    def create_widgets(self):
        """创建所有界面组件"""
        main_frame = tk.Frame(self.root, bg=self.colors['bg'])
        main_frame.pack(fill=tk.BOTH, expand=True, padx=3, pady=3)
        
        # ============ 顶部状态栏（2个独立标签）============
        top_status_frame = tk.Frame(main_frame, bg='#252525', relief=tk.SOLID, borderwidth=1)
        top_status_frame.pack(fill=tk.X, pady=(0, 5))
        
        # 锁定状态标签（左）
        self.status_locked_label = tk.Label(
            top_status_frame,
            text="🔒 已锁定: 无",
            bg='#252525',
            fg=self.colors['text_secondary'],
            font=('Microsoft YaHei UI', 8),
            anchor='w',
            padx=5,
            pady=3
        )
        self.status_locked_label.pack(side=tk.LEFT)
        
        # 模式状态标签（左，间距20）
        self.status_mode_label = tk.Label(
            top_status_frame,
            text="模式: 同步",
            bg='#252525',
            fg=self.colors['text_secondary'],
            font=('Microsoft YaHei UI', 8),
            anchor='w',
            padx=20,
            pady=3
        )
        self.status_mode_label.pack(side=tk.LEFT)
        
        # 物理手柄状态栏
        physical_frame = tk.Frame(main_frame, bg=self.colors['card_bg'], 
                                 relief=tk.SOLID, borderwidth=1)
        physical_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.physical_status_label = tk.Label(
            physical_frame, 
            text="🔍 正在检测手柄...",
            bg=self.colors['card_bg'], 
            fg=self.colors['text_secondary'],
            font=('Microsoft YaHei UI', 10)
        )
        self.physical_status_label.pack(pady=1)
        
        # 虚拟手柄卡片区
        self.gamepad_frame = tk.Frame(main_frame, bg=self.colors['bg'])
        self.gamepad_frame.pack(fill=tk.X, pady=(0, 5))
        self.gamepad_cards = []
        self.create_gamepad_cards()
        
        # 阀门按键区
        self.valve_frame = tk.Frame(main_frame, bg=self.colors['bg'])
        self.valve_frame.pack(fill=tk.X, pady=(0, 5))
        self.valve_buttons = []
        self.create_valve_buttons()
        
        # 控制按钮：初始状态根据 dependencies_ok 决定
        initial_state = tk.DISABLED if self.dependencies_ok is None else (
            tk.NORMAL if self.dependencies_ok else tk.DISABLED
        )
        
        self.control_btn = tk.Button(
            main_frame, 
            text="▶ 开始虚拟手柄",
            command=self.toggle_running,
            bg='#4CAF50', 
            fg='white',
            font=('Microsoft YaHei UI', 10, 'bold'),
            relief=tk.FLAT, 
            cursor='hand2', 
            height=2,
            state=initial_state
        )
        self.control_btn.pack(fill=tk.X, pady=(0, 5))
        
        # 日志面板
        log_container = tk.Frame(main_frame, bg=self.colors['card_bg'],
                                relief=tk.SOLID, borderwidth=1)
        log_container.pack(fill=tk.X, pady=(0, 2))
        
        log_header = tk.Frame(log_container, bg=self.colors['card_bg'], cursor='hand2')
        log_header.pack(fill=tk.X)
        log_header.bind('<Button-1>', lambda e: self.toggle_log_panel())
        
        tk.Label(log_header, text="📋 运行日志",
                bg=self.colors['card_bg'], fg=self.colors['text'],
                font=('Microsoft YaHei UI', 9, 'bold')).pack(side=tk.LEFT, padx=5, pady=6)
        
        self.log_toggle_label = tk.Label(log_header, text="▶",
                                         bg=self.colors['card_bg'], 
                                         fg=self.colors['text'],
                                         font=('Arial', 12, 'bold'))
        self.log_toggle_label.pack(side=tk.RIGHT, padx=10)
        
        self.log_text = scrolledtext.ScrolledText(
            log_container, 
            height=12, 
            width=50,
            bg='#1a1a1a', 
            fg=self.colors['text_secondary'],
            font=('Consolas', 9), 
            relief=tk.FLAT, 
            state=tk.DISABLED
        )
        
        # ============ 底部状态栏（3个独立标签）============
        bottom_status_frame = tk.Frame(main_frame, bg='#252525', relief=tk.SOLID, borderwidth=1)
        bottom_status_frame.pack(fill=tk.X)
        
        # 初始化状态标签（左）
        self.init_status_label = tk.Label(
            bottom_status_frame,
            text="初始化......",
            bg='#252525',
            fg=self.colors['text_secondary'],
            font=('Microsoft YaHei UI', 8),
            anchor='w',
            padx=5,
            pady=3
        )
        self.init_status_label.pack(side=tk.LEFT)
        
        # FPS标签（中）
        self.fps_label = tk.Label(
            bottom_status_frame,
            text="FPS: --",
            bg='#252525',
            fg=self.colors['text_secondary'],
            font=('Consolas', 8),
            anchor='center',
            pady=3
        )
        self.fps_label.pack(side=tk.LEFT, expand=True)
        
        # 使用说明标签（右）
        self.help_label = tk.Label(
            bottom_status_frame,
            text="📖 使用说明",
            bg='#252525',
            fg=self.colors['text_secondary'],
            font=('Microsoft YaHei UI', 8),
            anchor='e',
            cursor='hand2',
            padx=5,
            pady=3
        )
        self.help_label.pack(side=tk.RIGHT)
        self.help_label.bind('<Button-1>', lambda e: self.toggle_help())
        
        # 初始化锁定状态显示
        self.update_locked_status()
    
    def start_init_animation(self):
        """启动初始化动画（...动态显示）"""
        if self.is_initializing:
            dots = "." * (self.init_dot_count % 7)  # 0-6个点循环
            self.init_status_label.config(text=f"初始化{dots}")
            self.init_dot_count += 1
            self.root.after(300, self.start_init_animation)
    
    def stop_init_animation(self, success: bool):
        """停止初始化动画"""
        self.is_initializing = False
        if success:
            self.init_status_label.config(text="就绪", fg=self.colors['log_success'])
        else:
            self.init_status_label.config(text="依赖异常", fg=self.colors['log_error'])
    
    def on_dependency_check_complete(self, success: bool):
        """
        依赖检测完成回调
        
        Args:
            success: True=依赖OK，False=依赖异常
        """
        self.dependencies_ok = success
        self.stop_init_animation(success)
        
        # 更新开始按钮状态（需要同时满足依赖OK和手柄已连接）
        self._update_control_button_state()
    
    def on_dependency_status_update(self, log_type: str, message: str):
        """
        依赖检测状态回调（来自 dependency_checker）
        
        Args:
            log_type: "success" | "error" | "warning" | "info"
            message: 日志消息
        """
        # 输出到日志
        self.add_log(log_type, message)
    
    def create_gamepad_cards(self):
        """创建虚拟手柄卡片"""
        for widget in self.gamepad_frame.winfo_children():
            widget.destroy()
        self.gamepad_cards.clear()
        
        for i in range(self.gamepad_count):
            card_container = tk.Frame(self.gamepad_frame, bg=self.colors['bg'])
            card_container.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.BOTH)
            
            label = tk.Label(card_container, text=f"P{i+1}",
                           bg=self.colors['bg'], fg=self.colors['text'],
                           font=('Microsoft YaHei UI', 11, 'bold'))
            label.pack(pady=(0, 5))
            
            enabled = self.gamepad_enabled[i] if i < len(self.gamepad_enabled) else False
            border_color = self.colors['border_enabled'] if enabled else self.colors['border_disabled']
            border_frame = tk.Frame(card_container, bg=border_color, borderwidth=2)
            border_frame.pack(fill=tk.BOTH, expand=True)
            
            state_color = self.colors['state_not_created']
            status_text = "启用\n未创建" if enabled else "未启用\n未创建"
            
            card_btn = tk.Button(border_frame, text=status_text,
                               bg=state_color, 
                               fg=self.colors['text'] if enabled else self.colors['text_secondary'],
                               font=('Microsoft YaHei UI', 10, 'bold'),
                               relief=tk.RAISED, borderwidth=1, cursor='hand2',
                               command=lambda idx=i: self.toggle_gamepad(idx))
            card_btn.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
            
            self.gamepad_cards.append({
                'border_frame': border_frame, 
                'button': card_btn, 
                'index': i,
                'container': card_container
            })
    
    def create_valve_buttons(self):
        """创建阀门按键"""
        for widget in self.valve_frame.winfo_children():
            widget.destroy()
        self.valve_buttons.clear()
        
        for i in range(self.gamepad_count):
            btn_container = tk.Frame(self.valve_frame, bg=self.colors['bg'])
            btn_container.pack(side=tk.LEFT, padx=5, expand=True)
            
            enabled = self.gamepad_enabled[i] if i < len(self.gamepad_enabled) else False
            button_value = self.input_mapper.get_valve_bindings().get(i)
            bound = button_value is not None
            
            if bound:
                key_name = self.input_mapper.get_button_name(button_value)
                btn_text = f"🔘\n{key_name}"
            else:
                btn_text = "⭕\n未绑定"
            
            btn_bg = self.colors['card_bg'] if (bound and enabled) else self.colors['bg']
            btn_fg = self.colors['text'] if (bound and enabled) else self.colors['text_secondary']
            btn_relief = tk.SOLID if (bound and enabled) else tk.FLAT
            
            button = tk.Button(btn_container, text=btn_text, bg=btn_bg, fg=btn_fg,
                             font=('Microsoft YaHei UI', 9), width=8, height=3,
                             relief=btn_relief, borderwidth=2 if btn_relief == tk.SOLID else 0,
                             cursor='hand2' if enabled else 'arrow',
                             state=tk.NORMAL if enabled else tk.DISABLED,
                             command=lambda idx=i: self.on_valve_button_click(idx))
            button.pack()
            
            label_text = f"P{i+1}" + (" (禁用)" if not enabled else "")
            label = tk.Label(btn_container, text=label_text, bg=self.colors['bg'],
                           fg=self.colors['text_tertiary'] if not enabled else self.colors['text_secondary'],
                           font=('Microsoft YaHei UI', 8))
            label.pack(pady=(5, 0))
            
            self.valve_buttons.append({
                'button': button, 
                'label': label, 
                'index': i, 
                'bound': bound,
                'button_value': button_value
            })
    
    def detect_gamepad_once(self):
        """执行一次手柄检测"""
        gamepad = self.gamepad_detector.detect_gamepad()
        self.update_gamepad_status(gamepad)
    
    def start_gamepad_monitoring(self):
        """启动手柄热插拔监听"""
        self.gamepad_detector.callback = self.on_gamepad_changed
        self.gamepad_detector.start_monitoring(interval=1.0)
        self.add_log('info', '手柄热插拔监听已启动')
    
    def on_gamepad_changed(self, gamepad_info):
        """手柄状态变化回调（在后台线程中调用）"""
        self.root.after(0, self.update_gamepad_status, gamepad_info)
    
    def update_gamepad_status(self, gamepad_info: Optional[GamepadInfo]):
        """更新手柄状态显示"""
        self.current_gamepad_info = gamepad_info
        
        if gamepad_info is None:
            self.gamepad_connected = False
            self.physical_status_label.configure(
                text="✖ 未检测到手柄",
                fg='#FF5555'
            )
            self._update_control_button_state()
            self.add_log('warning', '手柄已断开')
            
            if self.is_running:
                self.add_log('error', '物理手柄断开，自动停止')
                self.toggle_running()
        else:
            if gamepad_info.is_xinput:
                self.gamepad_connected = True
                self.physical_status_label.configure(
                    text=f"🎮 {gamepad_info.name} - 已连接",
                    fg='#66BB6A'
                )
                self._update_control_button_state()
                self.add_log('success', f'检测到 XInput 手柄: {gamepad_info.name}')
            else:
                self.gamepad_connected = False
                self.physical_status_label.configure(
                    text=f"⚠️ {gamepad_info.name} - 非 XInput 手柄，需要安装中间件",
                    fg='#FF9800'
                )
                self._update_control_button_state()
                self.add_log('warning', f'检测到非 XInput 手柄: {gamepad_info.name}')
                self.add_log('info', '提示: 请安装 x360ce 等中间件转换为 XInput')
    
    def _update_control_button_state(self):
        """更新开始按钮状态（综合判断所有条件）"""
        # 开始按钮可用条件：
        # 1. 依赖检测通过 (dependencies_ok == True)
        # 2. 物理手柄已连接 (gamepad_connected == True)
        
        if self.dependencies_ok and self.gamepad_connected:
            self.control_btn.configure(state=tk.NORMAL)
        else:
            self.control_btn.configure(state=tk.DISABLED)
    
    def toggle_gamepad(self, index):
        """切换手柄启用状态"""
        if self.is_running:
            messagebox.showinfo("提示", "运行中无法切换手柄启用状态")
            return
        
        enabled_count = sum(self.gamepad_enabled)
        if self.gamepad_enabled[index] and enabled_count == 1:
            messagebox.showwarning("警告", "至少需要启用 1 个虚拟手柄")
            return
        
        self.gamepad_enabled[index] = not self.gamepad_enabled[index]
        self.vgm.set_enabled(index, self.gamepad_enabled[index])
        self.config_mgr.set_gamepad_enabled(index, self.gamepad_enabled[index])
        
        status = "启用" if self.gamepad_enabled[index] else "禁用"
        self.add_log('info', f'P{index+1} 已{status}')
        
        self.update_gamepad_display(index)
        self.update_valve_button(index)
    
    def update_gamepad_display(self, index):
        """更新手柄卡片显示"""
        if index >= len(self.gamepad_cards):
            return
        
        card_info = self.gamepad_cards[index]
        enabled = self.gamepad_enabled[index] if index < len(self.gamepad_enabled) else False
        border_color = self.colors['border_enabled'] if enabled else self.colors['border_disabled']
        card_info['border_frame'].configure(bg=border_color)
        
        if self.is_running and enabled:
            if self.current_mode == MappingMode.INDIVIDUAL and self.active_gamepad_index == index:
                status_text = "启动\n[正在运行]"
                state_color = self.colors['state_running']
                fg_color = '#ffffff'
                card_info['container'].configure(bg=self.colors['bg'])
                card_info['button'].configure(relief=tk.RAISED)
            elif self.current_mode == MappingMode.INDIVIDUAL and self.active_gamepad_index is not None:
                status_text = "启动\n[中立]"
                state_color = self.colors['state_running']
                fg_color = '#ffffff'
                card_info['container'].configure(bg='#151515')
                card_info['button'].configure(relief=tk.FLAT)
            else:
                status_text = "启动\n[正在运行]"
                state_color = self.colors['state_running']
                fg_color = '#ffffff'
                card_info['container'].configure(bg=self.colors['bg'])
                card_info['button'].configure(relief=tk.RAISED)
        else:
            status_text = "启用\n未创建" if enabled else "未启用\n未创建"
            state_color = self.colors['state_not_created']
            fg_color = self.colors['text'] if enabled else self.colors['text_secondary']
            card_info['container'].configure(bg=self.colors['bg'])
            card_info['button'].configure(relief=tk.RAISED)
        
        card_info['button'].configure(text=status_text, bg=state_color, fg=fg_color)
    
    def on_valve_button_click(self, index):
        """阀门按键点击"""
        if not self.gamepad_enabled[index] or self.is_running:
            return
        
        button_value = self.input_mapper.get_valve_bindings().get(index)
        
        if button_value is None:
            self.show_binding_dialog(index, current_button_name=None)
        else:
            key_name = self.input_mapper.get_button_name(button_value)
            self.show_binding_dialog(index, current_button_name=key_name)
    
    def show_binding_dialog(self, index, current_button_name=None):
        """显示绑定对话框"""
        def on_bound(gamepad_idx, btn_value):
            conflict_idx = self.input_mapper.check_valve_conflict(btn_value, exclude_index=gamepad_idx)
            if conflict_idx is not None:
                messagebox.showwarning(
                    "绑定冲突",
                    f"该按键已被 P{conflict_idx + 1} 使用！\n请选择其他按键。"
                )
                return
            
            self.input_mapper.set_valve_binding(gamepad_idx, btn_value)
            self.config_mgr.set_valve_binding(gamepad_idx, btn_value)
            
            key_name = self.input_mapper.get_button_name(btn_value)
            action = '换绑到' if current_button_name else '绑定到'
            self.add_log('success', f'P{gamepad_idx + 1} 阀门{action}: {key_name}')
            
            self.update_valve_button(gamepad_idx)
        
        def on_unbind():
            self.input_mapper.remove_valve_binding(index)
            self.config_mgr.remove_valve_binding(index)
            self.add_log('info', f'P{index + 1} 阀门已解绑')
            self.update_valve_button(index)
        
        ValveBindingDialog(
            self.root, 
            index, 
            physical_device_id=0,
            on_bound=on_bound,
            on_cancel=lambda: self.add_log('info', f'P{index + 1} 取消绑定'),
            on_unbind=on_unbind if current_button_name else None,
            current_button_name=current_button_name
        )
    
    def update_valve_button(self, index):
        """更新阀门按键显示"""
        if index >= len(self.valve_buttons):
            return
        
        button_info = self.valve_buttons[index]
        button_value = self.input_mapper.get_valve_bindings().get(index)
        enabled = self.gamepad_enabled[index] if index < len(self.gamepad_enabled) else False
        bound = button_value is not None
        
        if bound:
            key_name = self.input_mapper.get_button_name(button_value)
            btn_text = f"🔘\n{key_name}"
        else:
            btn_text = "⭕\n未绑定"
        
        btn_bg = self.colors['card_bg'] if (bound and enabled) else self.colors['bg']
        btn_fg = self.colors['text'] if (bound and enabled) else self.colors['text_secondary']
        btn_relief = tk.SOLID if (bound and enabled) else tk.FLAT
        
        button_info['button'].configure(
            text=btn_text,
            bg=btn_bg,
            fg=btn_fg,
            relief=btn_relief,
            borderwidth=2 if btn_relief == tk.SOLID else 0
        )
        button_info['bound'] = bound
        button_info['button_value'] = button_value
    
    def toggle_running(self):
        """切换运行状态"""
        if not self.gamepad_connected:
            messagebox.showerror("错误", "无法启动: 未连接 XInput 手柄")
            return
        
        if sum(self.gamepad_enabled) == 0:
            messagebox.showwarning("警告", "请至少启用 1 个虚拟手柄")
            return
        
        if not self.is_running:
            self.is_running = True
            
            if self.vgm.create_all_enabled():
                if self.input_mapper.start_mapping():
                    self.control_btn.configure(text="⏸ 停止虚拟手柄", bg='#F44336')
                    self.add_log('info', '虚拟手柄已启动')
                else:
                    self.vgm.destroy_all()
                    self.is_running = False
                    self.add_log('error', '映射引擎启动失败')
                    messagebox.showerror("错误", "映射引擎启动失败")
            else:
                self.is_running = False
                self.add_log('error', '虚拟手柄创建失败')
                messagebox.showerror("错误", "虚拟手柄创建失败")
        else:
            self.input_mapper.stop_mapping()
            self.vgm.destroy_all()
            self.control_btn.configure(text="▶ 开始虚拟手柄", bg='#4CAF50')
            self.add_log('info', '虚拟手柄已停止')
            self.is_running = False
        
        for i in range(self.gamepad_count):
            self.update_gamepad_display(i)
    
    def on_mapping_mode_changed(self, mode: MappingMode, active_index: Optional[int]):
        """映射模式变化回调"""
        self.current_mode = mode
        self.active_gamepad_index = active_index
        
        if mode == MappingMode.SYNC:
            self.status_mode_label.configure(text="模式: 同步", fg=self.colors['text_secondary'])
        else:
            self.status_mode_label.configure(
                text=f"模式: P{active_index + 1} 独立控制", 
                fg='#66BB6A'
            )
        
        for i in range(self.gamepad_count):
            self.update_gamepad_display(i)
    
    def on_key_locked(self, button_value: int, locked: bool):
        """按键锁定回调"""
        key_name = self.input_mapper.get_button_name(button_value)
        
        if locked:
            self.add_log('lock', f'按键 {key_name} 已锁定')
        else:
            self.add_log('lock', f'按键 {key_name} 已解锁')
        
        self.update_locked_status()
    
    def on_valve_progress(self, gamepad_index: int, progress: float):
        """阀门长按进度回调"""
        self.valve_progress_values[gamepad_index] = progress
    
    def on_lock_progress(self, button_value: int, progress: float):
        """所有按键的锁定进度回调"""
        pass
    
    def update_locked_status(self):
        """更新锁定状态显示"""
        locked_keys = self.input_mapper.get_locked_keys()
        
        if not locked_keys:
            self.status_locked_label.configure(text="🔒 已锁定: 无")
        elif len(locked_keys) <= 2:
            key_names = self.input_mapper.get_locked_key_names()
            self.status_locked_label.configure(text=f"🔒 已锁定: {', '.join(key_names)}")
        else:
            self.status_locked_label.configure(text=f"🔒 已锁定: {len(locked_keys)}+ 个")
    
    def start_ui_update_timer(self):
        """启动UI更新定时器"""
        if self.is_running:
            for i in range(self.gamepad_count):
                self.update_gamepad_display(i)
            
            self.update_fps_display()
        
        self.root.after(100, self.start_ui_update_timer)
    
    def update_fps_display(self):
        """更新FPS显示"""
        if not self.is_running:
            self.fps_label.configure(text="FPS: --")
            return
        
        fps_list = []
        for i in range(self.gamepad_count):
            if self.gamepad_enabled[i]:
                gamepad = self.vgm.get_gamepad(i)
                if gamepad:
                    fps = gamepad.get_fps()
                    if fps > 0:
                        fps_list.append(fps)
        
        if fps_list:
            avg_fps = sum(fps_list) / len(fps_list)
            self.fps_label.configure(text=f"FPS: {avg_fps:.1f}")
        else:
            self.fps_label.configure(text="FPS: 0")
    
    def toggle_log_panel(self):
        """展开/收起日志"""
        self.is_log_expanded = not self.is_log_expanded
        
        if self.is_log_expanded:
            self.log_text.pack(fill=tk.BOTH, expand=True, padx=2, pady=(0, 2))
            self.log_toggle_label.configure(text="▼")
            new_height = self.window_height + 180
            self.root.geometry(f"{self.window_width}x{new_height}")
        else:
            self.log_text.pack_forget()
            self.log_toggle_label.configure(text="▶")
            self.root.geometry(f"{self.window_width}x{self.window_height}")
    
    def toggle_help(self):
        """打开/关闭使用说明"""
        if self.help_window is not None and self.help_window.winfo_exists():
            self.help_window.destroy()
            self.help_window = None
            self.help_label.configure(fg=self.colors['text_secondary'])
        else:
            from UI.dialogs import HelpWindow
            current_height = self.window_height + 180 if self.is_log_expanded else self.window_height
            self.help_window = HelpWindow(
                self.root, self.colors, self.window_width, current_height, 
                lambda: self.help_label.configure(fg=self.colors['text_secondary'])
            )
            self.help_label.configure(fg='#66BB6A')
    
    def add_log(self, log_type, message):
        """添加日志（支持彩色显示）"""
        icons = {'success': '✅', 'warning': '⚠️', 'error': '❌', 'info': '🎮', 'lock': '🔒'}
        colors = {
            'success': self.colors['log_success'],
            'warning': self.colors['log_warning'],
            'error': self.colors['log_error'],
            'info': self.colors['log_info'],
            'lock': self.colors['log_lock']
        }
        
        now = datetime.now().strftime('%H:%M:%S')
        icon = icons.get(log_type, '•')
        color = colors.get(log_type, self.colors['text_secondary'])
        log_entry = f"[{now}] {icon} {message}\n"
        
        self.log_text.configure(state=tk.NORMAL)
        
        start_index = self.log_text.index(tk.END + "-1c")
        self.log_text.insert(tk.END, log_entry)
        end_index = self.log_text.index(tk.END + "-1c")
        
        tag_name = f"{log_type}_{now}_{id(message)}"
        self.log_text.tag_add(tag_name, start_index, end_index)
        self.log_text.tag_config(tag_name, foreground=color)
        
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)
    
    def on_closing(self):
        """窗口关闭事件"""
        if self.is_running:
            if messagebox.askokcancel("确认退出", "虚拟手柄正在运行,确定要退出吗?"):
                self.toggle_running()
                self.gamepad_detector.stop_monitoring()
                self.root.destroy()
        else:
            self.gamepad_detector.stop_monitoring()
            self.root.destroy()