# -*- coding: utf-8 -*-
# File: utils/config_manager.py
"""配置管理器 - 整合版本"""

import os
import json
import uuid
import requests
from pathlib import Path
from typing import Dict, List, Set, Optional


class ConfigManager:
    """配置管理器"""

    def __init__(self):
        # 配置文件路径（用户目录）
        self.config_dir = Path.home() / ".padsync"
        self.config_file = self.config_dir / "config.json"

        # 项目默认配置文件路径
        project_dir = Path(__file__).parent.parent
        self.default_config_file = project_dir / "config" / "default_config.json"

        # 加载配置
        self.config = self.load_config()

        # 从配置读取服务器地址
        self.server_url = self.config.get('server_url')

    def get_machine_code(self):
        """获取机器码（使用MAC地址）"""
        mac = uuid.getnode()
        return hex(mac)[2:].upper().zfill(12)

    def _load_default_config(self):
        """从 config/default_config.json 加载默认配置"""
        try:
            with open(self.default_config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                # 添加默认的新增配置项
                if 'gamepad_enabled' not in config:
                    config['gamepad_enabled'] = [True, True, False, False, False, False]
                # 只添加 license_code，不添加 machine_code
                config['license_code'] = ""
                return config
        except Exception as e:
            print(f"错误：无法读取配置文件 {self.default_config_file}: {e}")
            # 返回基础默认配置
            return {
                "gamepad_count": 2,
                "lock_activation_time": 3.0,
                "valve_bindings": {},
                "gamepad_enabled": [True, True, False, False, False, False],
                "server_url": "http://101.201.253.199",
                "license_code": ""
            }

    def load_config(self):
        """加载配置"""
        # 加载项目默认配置（包含 server_url）
        default_config = self._load_default_config()

        # 用户配置不存在，创建空用户配置
        if not self.config_file.exists():
            print("首次运行，创建用户配置文件")
            # 只保存用户相关的配置，不保存 server_url
            user_config = {
                "gamepad_count": default_config['gamepad_count'],
                "lock_activation_time": default_config['lock_activation_time'],
                "valve_bindings": default_config['valve_bindings'],
                "gamepad_enabled": default_config['gamepad_enabled'],
                "license_code": ""
            }
            self.config = default_config.copy()
            self.config.update(user_config)
            self.save_config()
            return self.config

        # 读取用户配置
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                user_config = json.load(f)
                # 合并：项目默认配置 + 用户配置
                config = default_config.copy()
                config.update(user_config)

                # 确保新增的配置项存在
                if 'gamepad_enabled' not in config:
                    config['gamepad_enabled'] = [True, True, False, False, False, False]

                return config
        except Exception as e:
            print(f"读取用户配置失败: {e}")
            return default_config

    def save_config(self):
        """保存配置（只保存用户相关配置）"""
        try:
            self.config_dir.mkdir(parents=True, exist_ok=True)
            # 只保存用户配置，排除敏感信息
            user_config = {
                "gamepad_count": self.config['gamepad_count'],
                "lock_activation_time": self.config['lock_activation_time'],
                "valve_bindings": self.config['valve_bindings'],
                "gamepad_enabled": self.config.get('gamepad_enabled', [True, True, False, False, False, False]),
                "license_code": self.config.get('license_code', "")
            }
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(user_config, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"保存配置失败: {e}")
            return False

    def get_config(self):
        """获取配置"""
        return self.config

    def get(self, key: str, default=None):
        """获取配置项"""
        return self.config.get(key, default)

    def set(self, key: str, value):
        """设置配置项"""
        self.config[key] = value

    # ==================== 激活验证 ====================

    def is_activated(self):
        """检查是否已激活"""
        return bool(self.config.get('license_code'))

    def activate(self, code):
        """激活软件"""
        try:
            response = requests.post(
                f"{self.server_url}/activate",
                json={
                    "code": code,
                    "machine_code": self.get_machine_code()
                },
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                if data.get('ok'):
                    # 激活成功，保存激活码
                    self.config['license_code'] = code
                    self.save_config()
                    return True, "激活成功"
                else:
                    reason = data.get('reason', 'unknown')
                    messages = {
                        'invalid_code': '无效的激活码',
                        'bound_other': '该激活码已被其他设备绑定'
                    }
                    return False, messages.get(reason, f'激活失败: {reason}')
            else:
                return False, f"服务器错误: {response.status_code}"
        except requests.exceptions.Timeout:
            return False, "连接超时，请检查网络"
        except requests.exceptions.ConnectionError:
            return False, "无法连接到服务器"
        except Exception as e:
            return False, f"激活失败: {str(e)}"

    def verify_license(self):
        """验证授权"""
        if not self.is_activated():
            return False

        try:
            response = requests.post(
                f"{self.server_url}/verify",
                json={
                    "code": self.config['license_code'],
                    "machine_code": self.get_machine_code()
                },
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                if data.get('ok'):
                    # print(f"授权验证成功，剩余天数: {data.get('remaining_days')}")
                    print(f"授权验证成功，时间: 永久")
                    return True
                else:
                    reason = data.get('reason', 'unknown')
                    print(f"授权验证失败: {reason}")
                    return False
            else:
                print(f"服务器错误: {response.status_code}")
                return False
        except Exception as e:
            print(f"验证授权失败: {e}")
            return False

    # ==================== 虚拟手柄配置 ====================

    def get_gamepad_count(self) -> int:
        """获取虚拟手柄数量"""
        return self.config.get('gamepad_count', 2)

    def set_gamepad_count(self, count: int):
        """设置虚拟手柄数量"""
        if 1 <= count <= 6:
            self.config['gamepad_count'] = count
            self.save_config()

    def get_gamepad_enabled(self) -> List[bool]:
        """获取虚拟手柄启用状态"""
        enabled = self.config.get('gamepad_enabled', [True] * 6)
        # 确保长度为6
        while len(enabled) < 6:
            enabled.append(False)
        return enabled[:6]

    def set_gamepad_enabled(self, index: int, enabled: bool):
        """设置虚拟手柄启用状态"""
        gamepad_enabled = self.get_gamepad_enabled()
        if 0 <= index < 6:
            gamepad_enabled[index] = enabled
            self.config['gamepad_enabled'] = gamepad_enabled
            self.save_config()

    def get_enabled_count(self) -> int:
        """获取启用的手柄数量"""
        return sum(self.get_gamepad_enabled())

    # ==================== 阀门绑定配置 ====================

    def get_valve_bindings(self) -> Dict[int, int]:
        """
        获取阀门按钮绑定

        Returns:
            {虚拟手柄索引: 物理按钮值}
        """
        bindings = self.config.get('valve_bindings', {})
        # 将字符串键转换为整数
        return {int(k): int(v) for k, v in bindings.items()}

    def set_valve_binding(self, gamepad_index: int, button_value: int):
        """设置阀门绑定"""
        bindings = self.get_valve_bindings()
        bindings[gamepad_index] = button_value
        # 保存时转换为字符串键（JSON要求）
        self.config['valve_bindings'] = {str(k): v for k, v in bindings.items()}
        self.save_config()

    def remove_valve_binding(self, gamepad_index: int):
        """移除阀门绑定"""
        bindings = self.get_valve_bindings()
        if gamepad_index in bindings:
            del bindings[gamepad_index]
            self.config['valve_bindings'] = {str(k): v for k, v in bindings.items()}
            self.save_config()

    def get_valve_binding(self, gamepad_index: int) -> Optional[int]:
        """获取指定手柄的阀门绑定"""
        bindings = self.get_valve_bindings()
        return bindings.get(gamepad_index)

    # ==================== 其他配置 ====================

    def get_lock_activation_time(self) -> float:
        """获取锁定激活时长（秒）"""
        return self.config.get('lock_activation_time', 3.0)

    def set_lock_activation_time(self, seconds: float):
        """设置锁定激活时长"""
        if seconds > 0:
            self.config['lock_activation_time'] = seconds
            self.save_config()

    def get_server_url(self) -> str:
        """获取服务器URL"""
        return self.config.get('server_url', 'http://101.201.253.199')


if __name__ == '__main__':
    # 测试代码
    print("=== 配置管理器测试 ===\n")

    config_mgr = ConfigManager()

    print(f"机器码: {config_mgr.get_machine_code()}")
    print(f"是否激活: {config_mgr.is_activated()}")
    print(f"手柄数量: {config_mgr.get_gamepad_count()}")
    print(f"启用状态: {config_mgr.get_gamepad_enabled()}")
    print(f"启用数量: {config_mgr.get_enabled_count()}")
    print(f"阀门绑定: {config_mgr.get_valve_bindings()}")
    print(f"锁定时长: {config_mgr.get_lock_activation_time()}秒")
    print(f"服务器URL: {config_mgr.get_server_url()}")

    # 测试设置
    print("\n测试设置...")
    config_mgr.set_gamepad_enabled(2, True)
    config_mgr.set_valve_binding(0, 256)  # LB

    print(f"启用状态: {config_mgr.get_gamepad_enabled()}")
    print(f"阀门绑定: {config_mgr.get_valve_bindings()}")

    print("\n测试完成")