# -*- coding: utf-8 -*-
# File: core/input_mapper.py
"""按键映射引擎 - 使用 Windows XInput API"""

import threading
import time
from typing import Optional, Callable, Dict, Set, List
from enum import Enum
from core.gamepad_detector import get_detector

# 延迟导入 vgamepad，避免在导入时就因为驱动问题而崩溃
vg = None
VGAMEPAD_AVAILABLE = False

def _try_import_vgamepad():
    """尝试导入 vgamepad 库"""
    global vg, VGAMEPAD_AVAILABLE
    if vg is not None:
        return VGAMEPAD_AVAILABLE
    
    try:
        import vgamepad as vgamepad_module
        vg = vgamepad_module
        VGAMEPAD_AVAILABLE = True
        return True
    except ImportError:
        print("警告: vgamepad 库未安装")
        return False
    except Exception as e:
        print(f"警告: vgamepad 库导入失败 ({e})")
        return False


class MappingMode(Enum):
    """映射模式"""
    SYNC = "同步"           # 同步模式：所有启用的手柄接收相同输入
    INDIVIDUAL = "独立"     # 独立模式：只有指定手柄接收输入


# 数字按键常量
BUTTON_A = 0x1000
BUTTON_B = 0x2000
BUTTON_X = 0x4000
BUTTON_Y = 0x8000
BUTTON_LB = 0x0100
BUTTON_RB = 0x0200
BUTTON_START = 0x0010
BUTTON_BACK = 0x0020
BUTTON_LS = 0x0040  # LS/M1
BUTTON_RS = 0x0080  # RS/M2
DPAD_UP = 0x0001
DPAD_DOWN = 0x0002
DPAD_LEFT = 0x0004
DPAD_RIGHT = 0x0008

# 扳机虚拟按键值
TRIGGER_LEFT = 0x0400
TRIGGER_RIGHT = 0x0800

# 摇杆方向虚拟按键值（使用更高的位避免冲突）
LEFT_STICK_UP = 0x10000
LEFT_STICK_DOWN = 0x20000
LEFT_STICK_LEFT = 0x40000
LEFT_STICK_RIGHT = 0x80000
RIGHT_STICK_UP = 0x100000
RIGHT_STICK_DOWN = 0x200000
RIGHT_STICK_LEFT = 0x400000
RIGHT_STICK_RIGHT = 0x800000

# 阈值配置
TRIGGER_THRESHOLD = 128       # 扳机阈值（0-255）
STICK_THRESHOLD = 16384       # 摇杆阈值（±32768）

# 按钮名称映射（完整版）
BUTTON_NAMES = {
    # 数字按键
    0x1000: "A",
    0x2000: "B",
    0x4000: "X",
    0x8000: "Y",
    0x0100: "LB",
    0x0200: "RB",
    0x0010: "START",
    0x0020: "BACK",
    0x0040: "LS/M1",
    0x0080: "RS/M2",
    0x0001: "方向键↑",
    0x0002: "方向键↓",
    0x0004: "方向键←",
    0x0008: "方向键→",
    # 扳机
    0x0400: "LT",
    0x0800: "RT",
    # 左摇杆方向
    0x10000: "左摇杆↑",
    0x20000: "左摇杆↓",
    0x40000: "左摇杆←",
    0x80000: "左摇杆→",
    # 右摇杆方向
    0x100000: "右摇杆↑",
    0x200000: "右摇杆↓",
    0x400000: "右摇杆←",
    0x800000: "右摇杆→",
}

# XInput 按钮到 vgamepad 按钮的映射（延迟初始化）
XINPUT_TO_VGAMEPAD = None

def _get_button_mapping():
    """获取按钮映射（延迟初始化）"""
    global XINPUT_TO_VGAMEPAD
    if XINPUT_TO_VGAMEPAD is not None:
        return XINPUT_TO_VGAMEPAD
    
    if not _try_import_vgamepad():
        return {}
    
    XINPUT_TO_VGAMEPAD = {
        0x0001: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_UP,
        0x0002: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_DOWN,
        0x0004: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_LEFT,
        0x0008: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_RIGHT,
        0x0010: vg.XUSB_BUTTON.XUSB_GAMEPAD_START,
        0x0020: vg.XUSB_BUTTON.XUSB_GAMEPAD_BACK,
        0x0040: vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_THUMB,
        0x0080: vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_THUMB,
        0x0100: vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_SHOULDER,
        0x0200: vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER,
        0x1000: vg.XUSB_BUTTON.XUSB_GAMEPAD_A,
        0x2000: vg.XUSB_BUTTON.XUSB_GAMEPAD_B,
        0x4000: vg.XUSB_BUTTON.XUSB_GAMEPAD_X,
        0x8000: vg.XUSB_BUTTON.XUSB_GAMEPAD_Y,
    }
    return XINPUT_TO_VGAMEPAD


class InputMapper:
    """按键映射引擎"""
    
    def __init__(self, virtual_gamepad_manager, physical_device_id: int = 0):
        """
        初始化映射引擎
        
        Args:
            virtual_gamepad_manager: 虚拟手柄管理器
            physical_device_id: 物理手柄设备ID
        """
        self.vgm = virtual_gamepad_manager
        self.physical_device_id = physical_device_id
        
        # 获取手柄检测器
        self.detector = get_detector()
        
        # 映射状态
        self.is_running = False
        self.mapping_thread: Optional[threading.Thread] = None
        
        # 阀门按钮配置（支持所有输入类型）
        self.valve_bindings: Dict[int, int] = {}  # {虚拟手柄索引: 虚拟按键值}
        self.valve_press_time: Dict[int, float] = {}  # 阀门按钮按下时间
        self.lock_activation_time = 3.0  # 锁定激活时间（秒）
        
        # 锁定的按键
        self.locked_keys: Set[int] = set()
        
        # 所有按键的长按时间记录（用于锁定功能）
        self.button_press_time: Dict[int, float] = {}  # {虚拟按键值: 按下时间}
        
        # 当前模式
        self.current_mode = MappingMode.SYNC
        self.active_gamepad_index: Optional[int] = None
        
        # 回调函数
        self.on_mode_changed: Optional[Callable[[MappingMode, Optional[int]], None]] = None
        self.on_key_locked: Optional[Callable[[int, bool], None]] = None
        self.on_valve_progress: Optional[Callable[[int, float], None]] = None
        self.on_lock_progress: Optional[Callable[[int, float], None]] = None  # 新增：所有按键的锁定进度回调
        
        print("按键映射引擎初始化完成")
    
    def convert_state_to_virtual_buttons(self, buttons: int, left_trigger: int, right_trigger: int,
                                         thumb_lx: int, thumb_ly: int, thumb_rx: int, thumb_ry: int) -> int:
        """
        将物理手柄状态转换为虚拟按键位（包括扳机和摇杆）
        
        Args:
            buttons: 原始按钮状态
            left_trigger: 左扳机值 (0-255)
            right_trigger: 右扳机值 (0-255)
            thumb_lx: 左摇杆 X 轴 (-32768 到 32767)
            thumb_ly: 左摇杆 Y 轴 (-32768 到 32767)
            thumb_rx: 右摇杆 X 轴 (-32768 到 32767)
            thumb_ry: 右摇杆 Y 轴 (-32768 到 32767)
            
        Returns:
            组合后的虚拟按键位
        """
        virtual_buttons = buttons
        
        # 扳机转换为虚拟按键
        if left_trigger > TRIGGER_THRESHOLD:
            virtual_buttons |= TRIGGER_LEFT
        if right_trigger > TRIGGER_THRESHOLD:
            virtual_buttons |= TRIGGER_RIGHT
        
        # 左摇杆方向转换为虚拟按键
        if thumb_ly > STICK_THRESHOLD:
            virtual_buttons |= LEFT_STICK_UP
        if thumb_ly < -STICK_THRESHOLD:
            virtual_buttons |= LEFT_STICK_DOWN
        if thumb_lx < -STICK_THRESHOLD:
            virtual_buttons |= LEFT_STICK_LEFT
        if thumb_lx > STICK_THRESHOLD:
            virtual_buttons |= LEFT_STICK_RIGHT
        
        # 右摇杆方向转换为虚拟按键
        if thumb_ry > STICK_THRESHOLD:
            virtual_buttons |= RIGHT_STICK_UP
        if thumb_ry < -STICK_THRESHOLD:
            virtual_buttons |= RIGHT_STICK_DOWN
        if thumb_rx < -STICK_THRESHOLD:
            virtual_buttons |= RIGHT_STICK_LEFT
        if thumb_rx > STICK_THRESHOLD:
            virtual_buttons |= RIGHT_STICK_RIGHT
        
        return virtual_buttons
    
    def set_valve_binding(self, gamepad_index: int, button_value: int):
        """
        设置阀门按钮绑定
        
        Args:
            gamepad_index: 虚拟手柄索引
            button_value: 虚拟按键值（支持数字按键、扳机、摇杆）
        """
        self.valve_bindings[gamepad_index] = button_value
        button_name = BUTTON_NAMES.get(button_value, f"按钮{button_value}")
        print(f"P{gamepad_index + 1} 单独控制绑定到: {button_name}")
    
    def remove_valve_binding(self, gamepad_index: int):
        """移除阀门按钮绑定"""
        if gamepad_index in self.valve_bindings:
            del self.valve_bindings[gamepad_index]
            print(f"P{gamepad_index + 1} 单独控制绑定已移除")
    
    def get_valve_bindings(self) -> Dict[int, int]:
        """获取所有阀门绑定"""
        return self.valve_bindings.copy()
    
    def check_valve_conflict(self, button_value: int, exclude_index: Optional[int] = None) -> Optional[int]:
        """
        检查阀门按钮冲突
        
        Args:
            button_value: 要检查的按钮值
            exclude_index: 排除的索引（用于重新绑定）
            
        Returns:
            如果冲突，返回已绑定的手柄索引；否则返回 None
        """
        for idx, btn in self.valve_bindings.items():
            if btn == button_value and idx != exclude_index:
                return idx
        return None
    
    def get_locked_keys(self) -> Set[int]:
        """获取锁定的按键（仅用于显示）"""
        return self.locked_keys.copy()
    
    def start_mapping(self) -> bool:
        """
        开始映射
        
        Returns:
            启动成功返回 True，否则返回 False
        """
        if self.is_running:
            print("映射引擎已在运行")
            return False
        
        if not _try_import_vgamepad():
            print("映射引擎无法启动：缺少 vgamepad 库或驱动")
            return False
        
        self.is_running = True
        self.mapping_thread = threading.Thread(target=self._mapping_loop, daemon=True)
        self.mapping_thread.start()
        print("映射引擎已启动")
        return True
    
    def stop_mapping(self):
        """停止映射"""
        if not self.is_running:
            return
        
        self.is_running = False
        if self.mapping_thread:
            self.mapping_thread.join(timeout=2)
        
        # 发送中立信号
        self.vgm.send_neutral_all()
        
        print("映射引擎已停止")
    
    def _mapping_loop(self):
        """映射主循环"""
        last_virtual_buttons = 0
        
        while self.is_running:
            try:
                # 读取物理手柄状态
                state = self.detector.get_state(self.physical_device_id)
                if state is None:
                    print("物理手柄断开")
                    break
                
                buttons = state.Gamepad.wButtons
                left_trigger = state.Gamepad.bLeftTrigger
                right_trigger = state.Gamepad.bRightTrigger
                thumb_lx = state.Gamepad.sThumbLX
                thumb_ly = state.Gamepad.sThumbLY
                thumb_rx = state.Gamepad.sThumbRX
                thumb_ry = state.Gamepad.sThumbRY
                
                # 转换为虚拟按键位（包括扳机和摇杆）
                virtual_buttons = self.convert_state_to_virtual_buttons(
                    buttons, left_trigger, right_trigger,
                    thumb_lx, thumb_ly, thumb_rx, thumb_ry
                )
                
                # 检查阀门按钮状态
                pressed_valves = self._check_valve_buttons(virtual_buttons)
                
                # 处理阀门按钮长按（用于进度显示）
                self._handle_valve_long_press(pressed_valves, virtual_buttons, last_virtual_buttons)
                
                # 处理所有按键的长按锁定
                self._handle_all_buttons_long_press(virtual_buttons, last_virtual_buttons)
                
                # 确定映射模式
                self._determine_mode(pressed_valves)
                
                # 执行映射
                self._execute_mapping(buttons, left_trigger, right_trigger, 
                                     thumb_lx, thumb_ly, thumb_rx, thumb_ry,
                                     virtual_buttons)
                
                last_virtual_buttons = virtual_buttons
                
                # 控制循环频率
                time.sleep(0.008)  # ~120 FPS
                
            except Exception as e:
                print(f"映射循环错误: {e}")
                time.sleep(0.1)
        
        self.is_running = False
        print("映射循环已退出")
    
    def _check_valve_buttons(self, virtual_buttons: int) -> List[int]:
        """检查哪些阀门按钮被按下（支持扳机和摇杆）"""
        pressed = []
        for gamepad_idx, button_value in self.valve_bindings.items():
            if virtual_buttons & button_value:
                pressed.append(gamepad_idx)
        return pressed
    
    def _handle_valve_long_press(self, pressed_valves: List[int], current_virtual_buttons: int, 
                                  last_virtual_buttons: int):
        """处理阀门按钮长按（用于进度显示，但不触发锁定）"""
        current_time = time.time()
        
        for gamepad_idx in pressed_valves:
            button_value = self.valve_bindings[gamepad_idx]
            
            # 按钮刚按下
            if not (last_virtual_buttons & button_value):
                self.valve_press_time[gamepad_idx] = current_time
            else:
                # 按钮持续按下
                press_duration = current_time - self.valve_press_time.get(gamepad_idx, current_time)
                
                # 发送进度回调（阀门按钮不触发锁定，只显示进度）
                if self.on_valve_progress and press_duration < self.lock_activation_time:
                    progress = press_duration / self.lock_activation_time
                    self.on_valve_progress(gamepad_idx, progress)
        
        # 按钮释放
        for gamepad_idx in list(self.valve_press_time.keys()):
            button_value = self.valve_bindings.get(gamepad_idx)
            if button_value and not (current_virtual_buttons & button_value):
                # 重置进度
                if self.on_valve_progress:
                    self.on_valve_progress(gamepad_idx, 0.0)
                del self.valve_press_time[gamepad_idx]
    
    def _handle_all_buttons_long_press(self, current_virtual_buttons: int, last_virtual_buttons: int):
        """处理所有按键的长按锁定功能"""
        current_time = time.time()
        
        # 获取所有可能的按键值
        all_button_values = list(BUTTON_NAMES.keys())
        
        # 检查每个按键
        for button_value in all_button_values:
            is_pressed = (current_virtual_buttons & button_value) != 0
            was_pressed = (last_virtual_buttons & button_value) != 0
            
            # 跳过阀门按钮（阀门按钮不应该被锁定）
            if button_value in self.valve_bindings.values():
                continue
            
            # 如果按键已经被锁定
            if button_value in self.locked_keys:
                # 检测到短按（按下后立即释放）-> 解除锁定
                if is_pressed and not was_pressed:
                    # 按键刚按下，记录时间
                    self.button_press_time[button_value] = current_time
                elif not is_pressed and was_pressed:
                    # 按键释放，检查是否为短按
                    if button_value in self.button_press_time:
                        press_duration = current_time - self.button_press_time[button_value]
                        # 短按（小于0.5秒）-> 解除锁定
                        if press_duration < 0.5:
                            self._unlock_key(button_value)
                        del self.button_press_time[button_value]
            else:
                # 按键未锁定的情况
                if is_pressed:
                    # 按键被按下
                    if not was_pressed:
                        # 按键刚按下，记录时间
                        self.button_press_time[button_value] = current_time
                    else:
                        # 按键持续按下，检查是否达到锁定时间
                        if button_value in self.button_press_time:
                            press_duration = current_time - self.button_press_time[button_value]
                            
                            # 发送进度回调
                            if self.on_lock_progress and press_duration < self.lock_activation_time:
                                progress = press_duration / self.lock_activation_time
                                self.on_lock_progress(button_value, progress)
                            
                            if press_duration >= self.lock_activation_time:
                                # 达到锁定时间，锁定按键
                                self._lock_key(button_value)
                                # 删除记录，避免重复触发
                                del self.button_press_time[button_value]
                                # 隐藏进度条
                                if self.on_lock_progress:
                                    self.on_lock_progress(button_value, 0.0)
                else:
                    # 按键被释放
                    if button_value in self.button_press_time:
                        # 隐藏进度条
                        if self.on_lock_progress:
                            self.on_lock_progress(button_value, 0.0)
                        del self.button_press_time[button_value]
    
    def _lock_key(self, button_value: int):
        """锁定按键"""
        self.locked_keys.add(button_value)
        print(f"[锁定] 按键 {BUTTON_NAMES.get(button_value, button_value)} 已锁定")
        if self.on_key_locked:
            self.on_key_locked(button_value, True)
    
    def _unlock_key(self, button_value: int):
        """解锁按键"""
        if button_value in self.locked_keys:
            self.locked_keys.remove(button_value)
            print(f"[锁定] 按键 {BUTTON_NAMES.get(button_value, button_value)} 已解锁")
            if self.on_key_locked:
                self.on_key_locked(button_value, False)
    
    def _determine_mode(self, pressed_valves: List[int]):
        """确定当前映射模式"""
        if len(pressed_valves) == 1:
            # 单个阀门按下 - 独立模式
            new_mode = MappingMode.INDIVIDUAL
            new_active = pressed_valves[0]
        else:
            # 0个或多个阀门按下 - 同步模式
            new_mode = MappingMode.SYNC
            new_active = None
        
        # 只在模式变化时触发回调
        if new_mode != self.current_mode or new_active != self.active_gamepad_index:
            self.current_mode = new_mode
            self.active_gamepad_index = new_active
            if self.on_mode_changed:
                self.on_mode_changed(self.current_mode, self.active_gamepad_index)
    
    def _execute_mapping(self, buttons: int, left_trigger: int, right_trigger: int,
                        thumb_lx: int, thumb_ly: int, thumb_rx: int, thumb_ry: int,
                        virtual_buttons: int):
        """执行按键映射"""
        
        if self.current_mode == MappingMode.SYNC:
            # 同步模式：所有启用的手柄
            for idx in self.vgm.get_enabled_indices():
                gamepad = self.vgm.get_gamepad(idx)
                if gamepad and gamepad.is_created():
                    self._map_to_virtual(gamepad.gamepad, buttons, left_trigger, right_trigger,
                                        thumb_lx, thumb_ly, thumb_rx, thumb_ry, virtual_buttons)
                    gamepad.update()
        
        elif self.current_mode == MappingMode.INDIVIDUAL:
            # 独立模式：只映射到激活的手柄
            for idx in self.vgm.get_enabled_indices():
                gamepad = self.vgm.get_gamepad(idx)
                if gamepad and gamepad.is_created():
                    if idx == self.active_gamepad_index:
                        # 激活的手柄：正常映射
                        self._map_to_virtual(gamepad.gamepad, buttons, left_trigger, right_trigger,
                                           thumb_lx, thumb_ly, thumb_rx, thumb_ry, virtual_buttons)
                    else:
                        # 其他手柄：发送中立信号
                        gamepad.send_neutral()
                    
                    gamepad.update()
    
    def _map_to_virtual(self, virtual_gamepad, buttons: int, left_trigger: int, right_trigger: int,
                       thumb_lx: int, thumb_ly: int, thumb_rx: int, thumb_ry: int, virtual_buttons: int):
        """映射到虚拟手柄"""
        if virtual_gamepad is None:
            return
        
        # 获取按钮映射
        button_mapping = _get_button_mapping()
        if not button_mapping:
            return
        
        # 映射数字按钮
        for xinput_btn, vgamepad_btn in button_mapping.items():
            # 跳过阀门按钮
            if xinput_btn in self.valve_bindings.values():
                continue
            
            # 如果按键被锁定，保持按下状态
            if xinput_btn in self.locked_keys:
                virtual_gamepad.press_button(vgamepad_btn)
            else:
                # 正常映射
                if buttons & xinput_btn:
                    virtual_gamepad.press_button(vgamepad_btn)
                else:
                    virtual_gamepad.release_button(vgamepad_btn)
        
        # 映射摇杆
        # 如果摇杆方向被锁定，则保持该方向的最大值
        final_lx = thumb_lx
        final_ly = thumb_ly
        final_rx = thumb_rx
        final_ry = thumb_ry
        
        # 左摇杆锁定处理
        if LEFT_STICK_LEFT in self.locked_keys:
            final_lx = -32768
        elif LEFT_STICK_RIGHT in self.locked_keys:
            final_lx = 32767
        
        if LEFT_STICK_UP in self.locked_keys:
            final_ly = 32767
        elif LEFT_STICK_DOWN in self.locked_keys:
            final_ly = -32768
        
        # 右摇杆锁定处理
        if RIGHT_STICK_LEFT in self.locked_keys:
            final_rx = -32768
        elif RIGHT_STICK_RIGHT in self.locked_keys:
            final_rx = 32767
        
        if RIGHT_STICK_UP in self.locked_keys:
            final_ry = 32767
        elif RIGHT_STICK_DOWN in self.locked_keys:
            final_ry = -32768
        
        virtual_gamepad.left_joystick(x_value=final_lx, y_value=final_ly)
        virtual_gamepad.right_joystick(x_value=final_rx, y_value=final_ry)
        
        # 映射扳机
        # 如果扳机被锁定，则保持全按下状态（255）
        final_lt = 255 if TRIGGER_LEFT in self.locked_keys else left_trigger
        final_rt = 255 if TRIGGER_RIGHT in self.locked_keys else right_trigger
        
        virtual_gamepad.left_trigger(value=final_lt)
        virtual_gamepad.right_trigger(value=final_rt)
    
    def get_button_name(self, button_value: int) -> str:
        """获取按钮名称"""
        return BUTTON_NAMES.get(button_value, f"按钮{button_value}")
    
    def get_locked_key_names(self) -> List[str]:
        """获取所有锁定按键的名称"""
        return [self.get_button_name(key) for key in self.locked_keys]


if __name__ == '__main__':
    # 测试代码
    print("=== 按键映射引擎测试 ===\n")
    
    if not _try_import_vgamepad():
        print("错误: 缺少 vgamepad 库或驱动")
        exit(1)
    
    from core.virtual_gamepad_manager import get_manager
    
    manager = get_manager(max_count=2)
    manager.set_enabled(0, True)
    manager.set_enabled(1, True)
    
    if not manager.create_all_enabled():
        print("虚拟手柄创建失败")
        exit(1)
    
    mapper = InputMapper(manager)
    
    # 绑定阀门（测试扳机和摇杆）
    mapper.set_valve_binding(0, TRIGGER_LEFT)      # P1 -> LT
    mapper.set_valve_binding(1, LEFT_STICK_UP)     # P2 -> 左摇杆↑
    
    # 设置回调
    def on_mode_changed(mode, active_idx):
        if active_idx is not None:
            print(f"模式切换: {mode.value} - P{active_idx + 1}")
    
    mapper.on_mode_changed = on_mode_changed
    
    print("启动映射，按 Ctrl+C 停止...\n")
    mapper.start_mapping()
    
    try:
        time.sleep(30)
    except KeyboardInterrupt:
        pass
    
    mapper.stop_mapping()
    manager.destroy_all()
    print("\n测试完成")