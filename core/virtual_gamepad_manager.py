# -*- coding: utf-8 -*-
# File: core/virtual_gamepad_manager.py
"""虚拟手柄管理器 - 创建和管理虚拟 Xbox 手柄"""

import time
import os
import sys
from typing import List, Optional, Dict
from enum import IntEnum

# 延迟导入 vgamepad，避免在导入时就因为驱动问题而崩溃
vg = None
VGAMEPAD_AVAILABLE = False
VGAMEPAD_ERROR_MSG = ""


def _try_import_vgamepad():
    """尝试导入 vgamepad 库"""
    global vg, VGAMEPAD_AVAILABLE, VGAMEPAD_ERROR_MSG
    if vg is not None:
        return VGAMEPAD_AVAILABLE
    
    try:
        import vgamepad as vgamepad_module
        vg = vgamepad_module
        VGAMEPAD_AVAILABLE = True
        print("✓ vgamepad 库导入成功")

        print("✓ vgamepad 库导入成功")
        return True
    except ImportError as e:
        error_msg = f"vgamepad 库未安装或导入失败: {e}"
        VGAMEPAD_ERROR_MSG = error_msg
        print(f"⚠️ {error_msg}")
        return False
    except Exception as e:
        error_msg = f"vgamepad 库导入异常: {e}"
        VGAMEPAD_ERROR_MSG = error_msg
        print(f"⚠️ {error_msg}")
        return False


class VirtualGamepadState(IntEnum):
    """虚拟手柄状态"""
    NOT_CREATED = 0  # 未创建
    CREATED = 1  # 已创建（运行中）
    ERROR = -1  # 错误状态


class VirtualGamepad:
    """单个虚拟手柄"""

    def __init__(self, index: int):
        """
        初始化虚拟手柄

        Args:
            index: 手柄索引 (0-5)
        """
        self.index = index
        self.gamepad = None  # 虚拟手柄实例
        self.state = VirtualGamepadState.NOT_CREATED
        self.enabled = True  # 是否启用
        self.last_update_time = 0.0
        self.fps = 0

    def create(self) -> bool:
        """
        创建虚拟手柄

        Returns:
            创建成功返回 True，否则返回 False
        """
        # 尝试导入 vgamepad
        if not _try_import_vgamepad():
            print(f"🎮 P{self.index + 1}: vgamepad 不可用")
            if VGAMEPAD_ERROR_MSG:
                print(f"🎮 详细错误: {VGAMEPAD_ERROR_MSG}")
            self.state = VirtualGamepadState.ERROR
            return False

        try:
            self.gamepad = vg.VX360Gamepad()
            self.state = VirtualGamepadState.CREATED
            self.last_update_time = time.time()
            print(f"🎮 P{self.index + 1}: 虚拟手柄创建成功")
            return True
        except Exception as e:
            error_detail = str(e)
            print(f"🎮 P{self.index + 1}: 虚拟手柄创建失败")
            print(f"🎮 错误详情: {error_detail}")
            
            # 提供针对性的解决建议
            if "ViGEmClient.dll" in error_detail or "Could not find module" in error_detail:
                print(f"🎮 可能原因: ViGEmClient.dll 缺失或无法加载")
                print(f"🎮 解决方案: 请确保 ViGEmBus 驱动已正确安装")
            elif "ViGEmBus" in error_detail or "driver" in error_detail.lower():
                print(f"🎮 可能原因: ViGEmBus 驱动未安装或未正常运行")
                print(f"🎮 解决方案: 请安装 ViGEmBus 驱动并重启计算机")
            
            self.state = VirtualGamepadState.ERROR
            return False

    def destroy(self):
        """销毁虚拟手柄"""
        if self.gamepad is not None:
            try:
                # 发送中立信号
                self.send_neutral()
                self.gamepad.update()
                self.gamepad = None
                self.state = VirtualGamepadState.NOT_CREATED
                print(f"P{self.index + 1}: 虚拟手柄已销毁")
            except Exception as e:
                print(f"P{self.index + 1}: 虚拟手柄销毁失败 - {e}")

    def send_neutral(self):
        """发送中立信号（所有按键释放）"""
        if self.gamepad is None:
            return

        try:
            # 释放所有按钮
            self.gamepad.reset()

            # 摇杆归中
            self.gamepad.left_joystick(x_value=0, y_value=0)
            self.gamepad.right_joystick(x_value=0, y_value=0)

            # 扳机归零
            self.gamepad.left_trigger(value=0)
            self.gamepad.right_trigger(value=0)

        except Exception as e:
            print(f"P{self.index + 1}: 发送挂起信号失败 - {e}")

    def update(self):
        """更新虚拟手柄状态"""
        if self.gamepad is None:
            return

        try:
            self.gamepad.update()

            # 计算 FPS
            current_time = time.time()
            delta_time = current_time - self.last_update_time
            if delta_time > 0:
                self.fps = int(1.0 / delta_time)
            self.last_update_time = current_time

        except Exception as e:
            print(f"P{self.index + 1}: 更新失败 - {e}")

    def is_created(self) -> bool:
        """检查手柄是否已创建"""
        return self.state == VirtualGamepadState.CREATED

    def get_fps(self) -> int:
        """获取当前 FPS"""
        return self.fps


class VirtualGamepadManager:
    """虚拟手柄管理器"""

    def __init__(self, max_count: int = 6):
        """
        初始化管理器

        Args:
            max_count: 最大虚拟手柄数量
        """
        self.max_count = max_count
        self.gamepads: List[VirtualGamepad] = []

        # 创建手柄对象（但不立即创建虚拟设备）
        for i in range(max_count):
            self.gamepads.append(VirtualGamepad(i))

        # 从配置读取虚拟手柄数量
        from utils.config_manager import ConfigManager
        config_manager = ConfigManager()
        gamepad_count = config_manager.config.get('gamepad_count', 2)
        print(f"配置的虚拟手柄数量: {gamepad_count}")

    def set_enabled(self, index: int, enabled: bool):
        """
        设置手柄启用状态

        Args:
            index: 手柄索引
            enabled: 是否启用
        """
        if 0 <= index < len(self.gamepads):
            self.gamepads[index].enabled = enabled
            # 只打印启用的手柄
            if enabled:
                print(f"虚拟手柄P{index + 1}: 启用")

    def get_enabled(self, index: int) -> bool:
        """获取手柄启用状态"""
        if 0 <= index < len(self.gamepads):
            return self.gamepads[index].enabled
        return False

    def get_enabled_count(self) -> int:
        """获取启用的手柄数量"""
        return sum(1 for gp in self.gamepads if gp.enabled)

    def get_enabled_indices(self) -> List[int]:
        """获取所有启用的手柄索引"""
        return [i for i, gp in enumerate(self.gamepads) if gp.enabled]

    def create_all_enabled(self) -> bool:
        """
        创建所有启用的虚拟手柄

        Returns:
            全部创建成功返回 True，否则返回 False
        """
        success_count = 0
        total_count = 0

        for gamepad in self.gamepads:
            if gamepad.enabled:
                total_count += 1
                if gamepad.create():
                    success_count += 1

        if success_count == total_count:
            print(f"所有启用的虚拟手柄创建成功 ({success_count}/{total_count})")
            return True
        else:
            print(f"部分虚拟手柄创建失败 ({success_count}/{total_count})")
            return False

    def destroy_all(self):
        """销毁所有虚拟手柄"""
        for gamepad in self.gamepads:
            if gamepad.is_created():
                gamepad.destroy()
        print("所有虚拟手柄已销毁")

    def send_neutral_all(self):
        """向所有已创建的虚拟手柄发送中立信号"""
        for gamepad in self.gamepads:
            if gamepad.is_created():
                gamepad.send_neutral()
                gamepad.update()

    def send_neutral_except(self, active_index: int):
        """
        向除指定索引外的所有手柄发送中立信号

        Args:
            active_index: 不发送中立信号的手柄索引
        """
        for i, gamepad in enumerate(self.gamepads):
            if i != active_index and gamepad.is_created():
                gamepad.send_neutral()
                gamepad.update()

    def update_all(self):
        """更新所有已创建的虚拟手柄"""
        for gamepad in self.gamepads:
            if gamepad.is_created():
                gamepad.update()

    def get_gamepad(self, index: int) -> Optional[VirtualGamepad]:
        """
        获取指定索引的虚拟手柄

        Args:
            index: 手柄索引

        Returns:
            VirtualGamepad 对象或 None
        """
        if 0 <= index < len(self.gamepads):
            return self.gamepads[index]
        return None

    def get_status_dict(self) -> Dict[int, Dict]:
        """
        获取所有手柄的状态字典

        Returns:
            {index: {'enabled': bool, 'created': bool, 'fps': int}}
        """
        status = {}
        for i, gamepad in enumerate(self.gamepads):
            status[i] = {
                'enabled': gamepad.enabled,
                'created': gamepad.is_created(),
                'fps': gamepad.get_fps() if gamepad.is_created() else 0
            }
        return status

    def is_any_created(self) -> bool:
        """检查是否有任何虚拟手柄已创建"""
        return any(gp.is_created() for gp in self.gamepads)

    def check_vgamepad_available(self) -> bool:
        """检查 vgamepad 库是否可用"""
        return is_vgamepad_available()


def is_vgamepad_available() -> bool:
    """返回 vgamepad 库是否已经安装"""
    return _try_import_vgamepad()


def is_vigem_driver_available() -> bool:
    """检测 ViGEmBus 驱动是否可用"""
    if not _try_import_vgamepad():
        return False

    try:
        test_pad = vg.VX360Gamepad()
        # 调用 reset/update 确保驱动交互正常，再释放对象
        test_pad.reset()
        test_pad.update()
        del test_pad
        return True
    except Exception:
        return False


# 单例管理器
_manager_instance: Optional[VirtualGamepadManager] = None


def get_manager(max_count: int = 6) -> VirtualGamepadManager:
    """获取全局虚拟手柄管理器实例"""
    global _manager_instance
    if _manager_instance is None:
        _manager_instance = VirtualGamepadManager(max_count)
    return _manager_instance


if __name__ == '__main__':
    # 测试代码
    print("=== 虚拟手柄管理器测试 ===\n")

    if not VGAMEPAD_AVAILABLE:
        print("错误: vgamepad 未安装")
        print("请安装: pip install vgamepad")
        exit(1)

    manager = VirtualGamepadManager(max_count=2)

    # 设置启用状态
    manager.set_enabled(0, True)
    manager.set_enabled(1, True)

    print(f"\n启用的手柄数量: {manager.get_enabled_count()}")
    print(f"启用的手柄索引: {manager.get_enabled_indices()}")

    # 创建虚拟手柄
    print("\n创建虚拟手柄...")
    if manager.create_all_enabled():
        print("创建成功！")

        # 模拟运行
        print("\n模拟运行 5 秒...")
        for i in range(50):
            manager.update_all()
            time.sleep(0.1)

        # 获取状态
        print("\n手柄状态:")
        for idx, status in manager.get_status_dict().items():
            print(f"P{idx + 1}: {status}")

        # 发送中立信号
        print("\n发送中立信号...")
        manager.send_neutral_all()

        # 销毁
        print("\n销毁虚拟手柄...")
        manager.destroy_all()
    else:
        print("创建失败！")

    print("\n测试完成")
