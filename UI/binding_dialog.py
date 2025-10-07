# -*- coding: utf-8 -*-
# File: UI/binding_dialog.py
"""阀门绑定对话框"""

import tkinter as tk
import threading
import time
from typing import Optional, Callable
from core.gamepad_detector import get_detector
import ctypes

# 导入虚拟按键常量
from core.input_mapper import (
    TRIGGER_LEFT, TRIGGER_RIGHT, TRIGGER_THRESHOLD,
    LEFT_STICK_UP, LEFT_STICK_DOWN, LEFT_STICK_LEFT, LEFT_STICK_RIGHT,
    RIGHT_STICK_UP, RIGHT_STICK_DOWN, RIGHT_STICK_LEFT, RIGHT_STICK_RIGHT,
    STICK_THRESHOLD
)


class ValveBindingDialog:
    """阀门按钮绑定对话框（支持数字按键、扳机、摇杆）"""
    
    def __init__(self, parent, gamepad_index: int, physical_device_id: int = 0,
                 on_bound: Optional[Callable[[int, int], None]] = None,
                 on_cancel: Optional[Callable] = None,
                 on_unbind: Optional[Callable] = None,
                 current_button_name: Optional[str] = None):
        """
        初始化绑定对话框
        
        Args:
            parent: 父窗口
            gamepad_index: 要绑定的虚拟手柄索引
            physical_device_id: 物理手柄设备ID
            on_bound: 绑定成功回调 (gamepad_index, button_value)
            on_cancel: 取消回调
            on_unbind: 解除绑定回调（当已有绑定时）
            current_button_name: 当前绑定的按钮名称（如果有）
        """
        self.gamepad_index = gamepad_index
        self.physical_device_id = physical_device_id
        self.on_bound = on_bound
        self.on_cancel = on_cancel
        self.on_unbind = on_unbind
        self.current_button_name = current_button_name
        self.has_binding = current_button_name is not None
        
        # 获取手柄检测器
        self.detector = get_detector()
        
        # 对话框
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("绑定阀门按钮")
        
        # 设置为模态
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # 无边框
        self.dialog.overrideredirect(True)
        
        # 半透明背景
        self.dialog.attributes('-alpha', 0.90)
        
        # 置顶显示
        self.dialog.attributes('-topmost', True)
        
        # 尺寸和位置（根据是否有绑定调整高度）
        width = 450
        height = 260 if self.has_binding else 220
        
        # 确保父窗口位置已更新
        parent.update_idletasks()
        
        parent_x = parent.winfo_x()
        parent_y = parent.winfo_y()
        parent_width = parent.winfo_width()
        parent_height = parent.winfo_height()
        
        x = parent_x + (parent_width - width) // 2
        y = parent_y + (parent_height - height) // 2
        
        self.dialog.geometry(f"{width}x{height}+{x}+{y}")
        self.dialog.configure(bg='#1a1a1a')
        
        # 监听相关
        self.is_listening = False
        self.listen_thread: Optional[threading.Thread] = None
        self.should_check_click = True
        
        # 记录对话框位置和大小
        self.dialog_x = x
        self.dialog_y = y
        self.dialog_width = width
        self.dialog_height = height
        
        # 创建界面
        self.create_widgets()
        
        # 绑定事件
        self.dialog.bind('<Escape>', lambda e: self.cancel_and_unbind())
        
        # 绑定全局鼠标点击事件（延迟绑定，避免初始化时误触发）
        self.dialog.after(500, self._bind_click_outside)
        
        # 强制获取焦点并置顶
        self.dialog.after(50, self._ensure_focus)
        
        # 开始监听
        self.start_listening()
    
    def _ensure_focus(self):
        """确保对话框获取焦点并置顶"""
        try:
            self.dialog.lift()
            self.dialog.focus_force()
        except:
            pass
    
    def _bind_click_outside(self):
        """绑定全局鼠标点击事件"""
        if self.should_check_click:
            # 绑定鼠标左键点击事件
            self.dialog.bind('<Button-1>', self._on_dialog_click)
            # 开始检查鼠标点击
            self._check_mouse_click()
    
    def _on_dialog_click(self, event):
        """对话框内部点击事件（不做任何事）"""
        pass
    
    def _check_mouse_click(self):
        """定期检查鼠标点击是否在对话框外部"""
        if not self.should_check_click:
            return
        
        try:
            # 获取鼠标按钮状态
            left_button_state = ctypes.windll.user32.GetAsyncKeyState(0x01)  # VK_LBUTTON
            
            # 检查左键是否被按下（最高位为1表示按下）
            if left_button_state & 0x8000:
                # 获取鼠标屏幕坐标
                class POINT(ctypes.Structure):
                    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
                
                point = POINT()
                ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
                
                mouse_x = point.x
                mouse_y = point.y
                
                # 检查鼠标是否在对话框外部
                if not (self.dialog_x <= mouse_x <= self.dialog_x + self.dialog_width and
                        self.dialog_y <= mouse_y <= self.dialog_y + self.dialog_height):
                    # 点击在对话框外部，关闭对话框
                    self.cancel()
                    return
        except Exception as e:
            pass
        
        # 继续检查（每 50ms 检查一次，更快响应）
        if self.should_check_click:
            self.dialog.after(50, self._check_mouse_click)
    
    def create_widgets(self):
        """创建界面元素"""
        main_frame = tk.Frame(self.dialog, bg='#1a1a1a')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=30, pady=30)
        
        # 如果有现有绑定，显示换绑标签
        if self.has_binding:
            rebind_label = tk.Label(main_frame, text=">>换绑<<",
                    bg='#1a1a1a', fg='#4CAF50',
                    font=('Microsoft YaHei UI', 18, 'bold'))
            rebind_label.pack(pady=(0, 10))
            
            # 当前绑定信息
            current_binding_label = tk.Label(main_frame,
                    text=f"当前: {self.current_button_name}",
                    bg='#1a1a1a', fg='#888888',
                    font=('Microsoft YaHei UI', 10))
            current_binding_label.pack(pady=(0, 15))
        else:
            # 图标
            icon_label = tk.Label(main_frame, text="[ 手柄 ]",
                    bg='#1a1a1a', fg='#66BB6A',
                    font=('Consolas', 24, 'bold'))
            icon_label.pack(pady=(0, 15))
        
        # 提示文字
        text_label = tk.Label(main_frame, 
                text=f"请在手柄上按下【单独控制开关】 P{self.gamepad_index + 1} 的按钮",
                bg='#1a1a1a', fg='#ffffff',
                font=('Microsoft YaHei UI', 13, 'bold'),
                justify=tk.CENTER)
        text_label.pack(pady=(0, 5))
        
        # 副标题
        subtitle_label = tk.Label(main_frame,
                text="(支持按键、扳机、摇杆方向)",
                bg='#1a1a1a', fg='#888888',
                font=('Microsoft YaHei UI', 9))
        subtitle_label.pack(pady=(0, 20))
        
        # 状态指示器（动画点）
        self.status_frame = tk.Frame(main_frame, bg='#1a1a1a')
        self.status_frame.pack()
        
        self.status_dots = []
        for i in range(3):
            dot = tk.Label(self.status_frame, text="●",
                          bg='#1a1a1a', fg='#666666',
                          font=('Arial', 16))
            dot.pack(side=tk.LEFT, padx=3)
            self.status_dots.append(dot)
        
        # 底部按钮区
        bottom_frame = tk.Frame(main_frame, bg='#1a1a1a')
        bottom_frame.pack(side=tk.BOTTOM, pady=(15, 0))
        
        # 如果有绑定，显示解除绑定按钮
        if self.has_binding and self.on_unbind:
            unbind_btn = tk.Button(bottom_frame, text="解除绑定",
                     bg='#FF9800', fg='white',
                     font=('Microsoft YaHei UI', 9),
                     relief=tk.FLAT, cursor='hand2',
                     width=10,
                     command=self.unbind)
            unbind_btn.pack(side=tk.LEFT, padx=5)
        
        # ESC 提示
        esc_label = tk.Label(bottom_frame, text="按 ESC 取消",
                bg='#1a1a1a', fg='#666666',
                font=('Microsoft YaHei UI', 9))
        esc_label.pack(side=tk.LEFT, padx=5)
        
        # 启动动画
        self.animate_dots()
    
    def animate_dots(self, index: int = 0):
        """动画效果"""
        if not self.is_listening:
            return
        
        # 重置所有点
        for dot in self.status_dots:
            dot.configure(fg='#666666')
        
        # 高亮当前点
        self.status_dots[index].configure(fg='#66BB6A')
        
        # 下一帧
        next_index = (index + 1) % 3
        self.dialog.after(300, lambda: self.animate_dots(next_index))
    
    def start_listening(self):
        """开始监听手柄按键"""
        if self.detector.xinput is None:
            self.show_error("XInput 不可用")
            return
        
        self.is_listening = True
        self.listen_thread = threading.Thread(target=self._listen_loop, daemon=True)
        self.listen_thread.start()
    
    def _listen_loop(self):
        """监听循环（支持数字按键、扳机、摇杆）"""
        last_buttons = 0
        last_left_trigger = 0
        last_right_trigger = 0
        last_thumb_lx = 0
        last_thumb_ly = 0
        last_thumb_rx = 0
        last_thumb_ry = 0
        
        while self.is_listening:
            try:
                state = self.detector.get_state(self.physical_device_id)
                if state is None:
                    self.dialog.after(0, lambda: self.show_error("手柄断开"))
                    break
                
                buttons = state.Gamepad.wButtons
                left_trigger = state.Gamepad.bLeftTrigger
                right_trigger = state.Gamepad.bRightTrigger
                thumb_lx = state.Gamepad.sThumbLX
                thumb_ly = state.Gamepad.sThumbLY
                thumb_rx = state.Gamepad.sThumbRX
                thumb_ry = state.Gamepad.sThumbRY
                
                # 检测数字按钮（从未按下到按下）
                if buttons != 0 and buttons != last_buttons:
                    new_pressed = buttons & ~last_buttons
                    if new_pressed:
                        button_value = self._get_first_pressed_button(new_pressed)
                        if button_value:
                            self.dialog.after(0, lambda bv=button_value: self.on_button_pressed(bv))
                            break
                
                # 检测左扳机（从低到高）
                if left_trigger > TRIGGER_THRESHOLD and last_left_trigger <= TRIGGER_THRESHOLD:
                    self.dialog.after(0, lambda: self.on_button_pressed(TRIGGER_LEFT))
                    break
                
                # 检测右扳机（从低到高）
                if right_trigger > TRIGGER_THRESHOLD and last_right_trigger <= TRIGGER_THRESHOLD:
                    self.dialog.after(0, lambda: self.on_button_pressed(TRIGGER_RIGHT))
                    break
                
                # 检测左摇杆方向
                stick_button = self._detect_stick_direction(
                    thumb_lx, thumb_ly, last_thumb_lx, last_thumb_ly, is_left=True
                )
                if stick_button:
                    self.dialog.after(0, lambda sb=stick_button: self.on_button_pressed(sb))
                    break
                
                # 检测右摇杆方向
                stick_button = self._detect_stick_direction(
                    thumb_rx, thumb_ry, last_thumb_rx, last_thumb_ry, is_left=False
                )
                if stick_button:
                    self.dialog.after(0, lambda sb=stick_button: self.on_button_pressed(sb))
                    break
                
                # 更新上一帧状态
                last_buttons = buttons
                last_left_trigger = left_trigger
                last_right_trigger = right_trigger
                last_thumb_lx = thumb_lx
                last_thumb_ly = thumb_ly
                last_thumb_rx = thumb_rx
                last_thumb_ry = thumb_ry
                
                time.sleep(0.05)  # 20Hz 检测频率
                
            except Exception as e:
                print(f"监听循环错误: {e}")
                time.sleep(0.1)
        
        self.is_listening = False
    
    def _get_first_pressed_button(self, buttons: int) -> Optional[int]:
        """获取第一个按下的按钮"""
        if buttons == 0:
            return None
        
        # 取得最低位的 1
        first_button = buttons & -buttons
        return first_button if first_button != 0 else None
    
    def _detect_stick_direction(self, x: int, y: int, last_x: int, last_y: int, 
                               is_left: bool) -> Optional[int]:
        """
        检测摇杆方向（从中立到方向的变化）
        
        Args:
            x: 当前 X 轴位置
            y: 当前 Y 轴位置
            last_x: 上一帧 X 轴位置
            last_y: 上一帧 Y 轴位置
            is_left: 是否为左摇杆
            
        Returns:
            摇杆方向虚拟按键值，或 None
        """
        # 检测上方（Y > 阈值）
        if y > STICK_THRESHOLD and abs(last_y) <= STICK_THRESHOLD:
            return LEFT_STICK_UP if is_left else RIGHT_STICK_UP
        
        # 检测下方（Y < -阈值）
        if y < -STICK_THRESHOLD and abs(last_y) <= STICK_THRESHOLD:
            return LEFT_STICK_DOWN if is_left else RIGHT_STICK_DOWN
        
        # 检测左侧（X < -阈值）
        if x < -STICK_THRESHOLD and abs(last_x) <= STICK_THRESHOLD:
            return LEFT_STICK_LEFT if is_left else RIGHT_STICK_LEFT
        
        # 检测右侧（X > 阈值）
        if x > STICK_THRESHOLD and abs(last_x) <= STICK_THRESHOLD:
            return LEFT_STICK_RIGHT if is_left else RIGHT_STICK_RIGHT
        
        return None
    
    def on_button_pressed(self, button_value: int):
        """按钮被按下"""
        self.is_listening = False
        
        # 短暂显示成功状态
        for dot in self.status_dots:
            dot.configure(fg='#66BB6A')
        
        # 延迟关闭，让用户看到反馈
        self.dialog.after(200, lambda: self._complete_binding(button_value))
    
    def _complete_binding(self, button_value: int):
        """完成绑定"""
        self.should_check_click = False  # 停止点击检查
        if self.on_bound:
            self.on_bound(self.gamepad_index, button_value)
        self.close()
    
    def show_error(self, message: str):
        """显示错误"""
        self.is_listening = False
        self.should_check_click = False  # 停止点击检查
        
        # 清空界面
        for widget in self.dialog.winfo_children():
            widget.destroy()
        
        # 显示错误信息
        error_frame = tk.Frame(self.dialog, bg='#1a1a1a')
        error_frame.pack(fill=tk.BOTH, expand=True, padx=30, pady=30)
        
        error_icon = tk.Label(error_frame, text="[ X ]",
                bg='#1a1a1a', fg='#FF5555',
                font=('Consolas', 36, 'bold'))
        error_icon.pack(pady=(0, 20))
        
        error_text = tk.Label(error_frame, text=message,
                bg='#1a1a1a', fg='#FF5555',
                font=('Microsoft YaHei UI', 12))
        error_text.pack()
        
        # 3秒后自动关闭
        self.dialog.after(3000, self.cancel)
    
    def unbind(self):
        """解除绑定"""
        self.is_listening = False
        self.should_check_click = False
        if self.on_unbind:
            self.on_unbind()
        self.close()
    
    def cancel_and_unbind(self):
        """按ESC取消：如果已有绑定，则清空绑定"""
        self.is_listening = False
        self.should_check_click = False
        if self.has_binding and self.on_unbind:
            # 已有绑定，清空绑定
            self.on_unbind()
        else:
            # 未绑定，只是取消操作
            if self.on_cancel:
                self.on_cancel()
        self.close()
    
    def cancel(self):
        """点击外部取消：不做任何操作，直接关闭"""
        self.is_listening = False
        self.should_check_click = False
        if self.on_cancel:
            self.on_cancel()
        self.close()
    
    def close(self):
        """关闭对话框"""
        self.is_listening = False
        self.should_check_click = False
        try:
            self.dialog.grab_release()
            self.dialog.destroy()
        except:
            pass


class ValveUnbindDialog:
    """阀门解绑确认对话框"""
    
    def __init__(self, parent, gamepad_index: int, button_name: str,
                 on_rebind: Optional[Callable] = None,
                 on_unbind: Optional[Callable] = None):
        """
        初始化解绑对话框
        
        Args:
            parent: 父窗口
            gamepad_index: 虚拟手柄索引
            button_name: 当前绑定的按钮名称
            on_rebind: 重新绑定回调
            on_unbind: 解除绑定回调
        """
        self.gamepad_index = gamepad_index
        self.button_name = button_name
        self.on_rebind = on_rebind
        self.on_unbind = on_unbind
        
        # 对话框
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("单独控制开关")
        
        # 设置为模态
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # 无边框
        self.dialog.overrideredirect(True)
        
        # 半透明背景
        self.dialog.attributes('-alpha', 0.90)
        
        # 置顶显示
        self.dialog.attributes('-topmost', True)
        
        # 尺寸和位置
        width = 350
        height = 180
        
        # 居中显示
        self.dialog.update_idletasks()
        
        parent.update_idletasks()
        parent_x = parent.winfo_x()
        parent_y = parent.winfo_y()
        parent_width = parent.winfo_width()
        parent_height = parent.winfo_height()
        
        x = parent_x + (parent_width - width) // 2
        y = parent_y + (parent_height - height) // 2
        self.dialog.geometry(f"{width}x{height}+{x}+{y}")
        self.dialog.configure(bg='#1a1a1a')
        
        # 创建界面
        self.create_widgets()
        
        # 绑定ESC关闭
        self.dialog.bind('<Escape>', lambda e: self.dialog.destroy())
        
        # 绑定失去焦点关闭
        self.dialog.bind('<FocusOut>', lambda e: self.dialog.destroy())
        
        # 强制获取焦点并置顶
        self.dialog.after(50, self._ensure_focus)
    
    def _ensure_focus(self):
        """确保对话框获取焦点并置顶"""
        try:
            self.dialog.lift()
            self.dialog.focus_force()
        except:
            pass
    
    def create_widgets(self):
        """创建界面元素"""
        main_frame = tk.Frame(self.dialog, bg='#1a1a1a')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=30, pady=25)
        
        # 标题
        title_label = tk.Label(main_frame, text="[ 单独控制开关 ]",
                bg='#1a1a1a', fg='#66BB6A',
                font=('Microsoft YaHei UI', 14, 'bold'))
        title_label.pack(pady=(0, 15))
        
        # 当前绑定信息
        info_frame = tk.Frame(main_frame, bg='#2a2a2a', relief=tk.SOLID, borderwidth=1)
        info_frame.pack(fill=tk.X, pady=(0, 15))
        
        info_label = tk.Label(info_frame, 
                text=f"P{self.gamepad_index + 1} 当前绑定: {self.button_name}",
                bg='#2a2a2a', fg='#66BB6A',
                font=('Microsoft YaHei UI', 11))
        info_label.pack(pady=10)
        
        # 换绑标签（模拟按钮效果，可点击）
        rebind_label = tk.Label(main_frame, text=">>换绑<<",
                 bg='#1a1a1a', fg='#4CAF50',
                 font=('Microsoft YaHei UI', 16, 'bold'),
                 cursor='hand2')
        rebind_label.pack(pady=(5, 8))
        rebind_label.bind('<Button-1>', lambda e: self.rebind())
        
        # 按钮区域
        button_frame = tk.Frame(main_frame, bg='#1a1a1a')
        button_frame.pack(fill=tk.X)
        
        # 解除绑定按钮
        unbind_btn = tk.Button(button_frame, text="解除绑定",
                 bg='#FF9800', fg='white',
                 font=('Microsoft YaHei UI', 10, 'bold'),
                 relief=tk.FLAT, cursor='hand2',
                 width=12, height=2,
                 command=self.unbind)
        unbind_btn.pack(pady=3)
    
    def rebind(self):
        """重新绑定"""
        self.dialog.grab_release()
        if self.on_rebind:
            self.on_rebind()
        self.dialog.destroy()
    
    def unbind(self):
        """解除绑定"""
        self.dialog.grab_release()
        if self.on_unbind:
            self.on_unbind()
        self.dialog.destroy()


if __name__ == '__main__':
    # 测试代码
    def test_binding_dialog():
        root = tk.Tk()
        root.title("测试")
        root.geometry("600x400")
        root.configure(bg='#1e1e1e')
        
        def on_bound(idx, btn):
            from core.input_mapper import BUTTON_NAMES
            btn_name = BUTTON_NAMES.get(btn, f"按钮{btn}")
            print(f"绑定成功: P{idx + 1} -> {btn_name} (0x{btn:X})")
        
        def on_cancel():
            print("取消绑定")
        
        def show_binding():
            ValveBindingDialog(root, 0, on_bound=on_bound, on_cancel=on_cancel)
        
        tk.Button(root, text="显示绑定对话框\n(支持按键/扳机/摇杆)", command=show_binding,
                 font=('Microsoft YaHei UI', 12), width=20, height=3).pack(pady=50)
        
        def show_unbind():
            ValveUnbindDialog(root, 0, "LT",
                            on_rebind=lambda: print("重新绑定"),
                            on_unbind=lambda: print("解除绑定"))
        
        tk.Button(root, text="显示解绑对话框", command=show_unbind,
                 font=('Microsoft YaHei UI', 12), width=20, height=2).pack(pady=10)
        
        root.mainloop()
    
    test_binding_dialog()