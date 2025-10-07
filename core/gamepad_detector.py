# -*- coding: utf-8 -*-
# File: core/gamepad_detector.py
"""手柄检测模块 - 简化版（使用 Windows XInput API）"""

import threading
import time
import ctypes
from ctypes import wintypes
from typing import Optional, Callable


# XInput 常量
XINPUT_GAMEPAD_DPAD_UP = 0x0001
XINPUT_GAMEPAD_DPAD_DOWN = 0x0002
XINPUT_GAMEPAD_DPAD_LEFT = 0x0004
XINPUT_GAMEPAD_DPAD_RIGHT = 0x0008
XINPUT_GAMEPAD_START = 0x0010
XINPUT_GAMEPAD_BACK = 0x0020
XINPUT_GAMEPAD_LEFT_THUMB = 0x0040   # LS/M1（左摇杆按键 = M1）
XINPUT_GAMEPAD_RIGHT_THUMB = 0x0080  # RS/M2（右摇杆按键 = M2）
XINPUT_GAMEPAD_LEFT_SHOULDER = 0x0100
XINPUT_GAMEPAD_RIGHT_SHOULDER = 0x0200
XINPUT_GAMEPAD_A = 0x1000
XINPUT_GAMEPAD_B = 0x2000
XINPUT_GAMEPAD_X = 0x4000
XINPUT_GAMEPAD_Y = 0x8000

# 错误码
ERROR_SUCCESS = 0
ERROR_DEVICE_NOT_CONNECTED = 1167


# XInput 结构体
class XINPUT_GAMEPAD(ctypes.Structure):
    _fields_ = [
        ('wButtons', wintypes.WORD),
        ('bLeftTrigger', wintypes.BYTE),
        ('bRightTrigger', wintypes.BYTE),
        ('sThumbLX', wintypes.SHORT),
        ('sThumbLY', wintypes.SHORT),
        ('sThumbRX', wintypes.SHORT),
        ('sThumbRY', wintypes.SHORT),
    ]


class XINPUT_STATE(ctypes.Structure):
    _fields_ = [
        ('dwPacketNumber', wintypes.DWORD),
        ('Gamepad', XINPUT_GAMEPAD),
    ]


class GamepadInfo:
    """手柄信息"""
    def __init__(self, name: str, device_id: int):
        self.name = name
        self.is_xinput = True  # Windows XInput 始终为 True
        self.device_id = device_id
    
    def __repr__(self):
        return f"GamepadInfo(name='{self.name}', device_id={self.device_id})"


class GamepadDetector:
    """手柄检测器 - 使用 Windows XInput API"""
    
    def __init__(self, callback: Optional[Callable[[Optional[GamepadInfo]], None]] = None):
        """
        初始化手柄检测器
        
        Args:
            callback: 手柄状态变化回调函数
        """
        self.callback = callback
        self.current_gamepad: Optional[GamepadInfo] = None
        self.is_monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None
        
        # 加载 XInput DLL
        try:
            self.xinput = ctypes.windll.xinput1_4
        except:
            try:
                self.xinput = ctypes.windll.xinput1_3
            except:
                try:
                    self.xinput = ctypes.windll.xinput9_1_0
                except:
                    print("错误: 无法加载 XInput DLL")
                    self.xinput = None
    
    def get_state(self, device_id: int = 0) -> Optional[XINPUT_STATE]:
        """
        获取手柄状态
        
        Args:
            device_id: 手柄设备ID (0-3)
            
        Returns:
            XINPUT_STATE 或 None
        """
        if self.xinput is None:
            return None
        
        state = XINPUT_STATE()
        result = self.xinput.XInputGetState(device_id, ctypes.byref(state))
        
        if result == ERROR_SUCCESS:
            return state
        else:
            return None
    
    def detect_gamepad(self) -> Optional[GamepadInfo]:
        """
        检测手柄
        
        Returns:
            GamepadInfo 如果检测到手柄，否则返回 None
        """
        if self.xinput is None:
            return None
        
        # 检测 4 个 XInput 设备槽位
        for i in range(4):
            state = self.get_state(i)
            if state is not None:
                return GamepadInfo(
                    name=f"Xbox 360 Controller (设备 {i})",
                    device_id=i
                )
        
        return None
    
    def start_monitoring(self, interval: float = 1.0):
        """
        开始监听手柄状态变化
        
        Args:
            interval: 检测间隔（秒）
        """
        if self.is_monitoring:
            print("手柄监听已在运行")
            return
        
        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, args=(interval,), daemon=True)
        self.monitor_thread.start()
        print("开始监听手柄状态变化")
    
    def stop_monitoring(self):
        """停止监听手柄状态变化"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2)
        print("停止监听手柄状态")
    
    def _monitor_loop(self, interval: float):
        """监听循环"""
        while self.is_monitoring:
            try:
                # 检测当前手柄
                detected_gamepad = self.detect_gamepad()
                
                # 判断状态是否变化
                changed = False
                
                if detected_gamepad is None and self.current_gamepad is not None:
                    # 手柄断开
                    print(f"手柄已断开: {self.current_gamepad.name}")
                    changed = True
                elif detected_gamepad is not None and self.current_gamepad is None:
                    # 手柄连接
                    print(f"检测到手柄: {detected_gamepad.name}")
                    changed = True
                elif detected_gamepad and self.current_gamepad:
                    # 手柄更换
                    if detected_gamepad.device_id != self.current_gamepad.device_id:
                        print(f"手柄已更换: 设备{self.current_gamepad.device_id} -> 设备{detected_gamepad.device_id}")
                        changed = True
                
                if changed:
                    self.current_gamepad = detected_gamepad
                    if self.callback:
                        self.callback(detected_gamepad)
                
            except Exception as e:
                print(f"监听循环错误: {e}")
            
            time.sleep(interval)
    
    def get_current_gamepad(self) -> Optional[GamepadInfo]:
        """获取当前连接的手柄信息"""
        return self.current_gamepad


# 单例检测器
_detector_instance: Optional[GamepadDetector] = None


def get_detector() -> GamepadDetector:
    """获取全局手柄检测器实例"""
    global _detector_instance
    if _detector_instance is None:
        _detector_instance = GamepadDetector()
    return _detector_instance

if __name__ == '__main__':
    # 测试代码
    print("=== 手柄检测测试 ===")
    
    detector = GamepadDetector(callback=lambda gp: print(f"回调: {gp}"))
    
    print("\n初始检测:")
    gamepad = detector.detect_gamepad()
    if gamepad:
        print(f"检测到: {gamepad}")
        
        # 读取按键状态
        state = detector.get_state(gamepad.device_id)
        if state:
            print(f"按钮状态: 0x{state.Gamepad.wButtons:04X}")
    else:
        print("未检测到手柄")
    
    print("\n开始热插拔监听（10秒）...")
    detector.start_monitoring(interval=0.5)
    
    try:
        time.sleep(10)
    except KeyboardInterrupt:
        pass
    
    detector.stop_monitoring()
    print("\n测试完成")