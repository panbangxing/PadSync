# -*- coding: utf-8 -*-
# File: utils/dependency_config.py
"""依赖配置管理器 - 独立管理依赖状态，不影响授权系统"""

import json
import os


class DependencyConfig:
    """依赖配置管理器（独立于授权系统）"""
    
    def __init__(self):
        """初始化"""
        # 配置文件路径（与授权配置分离）
        self.config_file = self._get_config_path()
        self.config = self._load_config()
    
    def _get_config_path(self) -> str:
        """获取配置文件路径"""
        # 使用独立的配置文件，避免与授权系统冲突
        if hasattr(os, 'path') and hasattr(os.path, 'expanduser'):
            # 用户目录下的独立配置
            user_dir = os.path.expanduser('~')
            config_dir = os.path.join(user_dir, '.padsync')
            os.makedirs(config_dir, exist_ok=True)
            return os.path.join(config_dir, 'dependency.json')
        else:
            # 当前目录
            return 'dependency.json'
    
    def _load_config(self) -> dict:
        """加载配置"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        
        # 默认配置
        return {
            'ViGEmClient.dll': False,
            'ViGEmBus_driver': False
        }
    
    def _save_config(self):
        """保存配置"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"保存依赖配置失败: {e}")
    
    def get_dependency_status(self) -> dict:
        """
        获取依赖状态
        
        Returns:
            {
                "ViGEmClient.dll": bool,
                "ViGEmBus_driver": bool
            }
        """
        return {
            'ViGEmClient.dll': self.config.get('ViGEmClient.dll', False),
            'ViGEmBus_driver': self.config.get('ViGEmBus_driver', False)
        }
    
    def set_dependency_status(self, dll_ok: bool, driver_ok: bool):
        """
        设置依赖状态并保存
        
        Args:
            dll_ok: ViGEmClient.dll 是否就绪
            driver_ok: ViGEmBus 驱动是否就绪
        """
        self.config['ViGEmClient.dll'] = dll_ok
        self.config['ViGEmBus_driver'] = driver_ok
        self._save_config()
    
    def is_all_dependencies_ready(self) -> bool:
        """
        检查所有依赖是否就绪
        
        Returns:
            True: 所有依赖都是 True
            False: 有任意依赖是 False
        """
        status = self.get_dependency_status()
        return status.get('ViGEmClient.dll', False) and status.get('ViGEmBus_driver', False)
    
    def reset(self):
        """重置依赖状态（用于测试或重新检测）"""
        self.config['ViGEmClient.dll'] = False
        self.config['ViGEmBus_driver'] = False
        self._save_config()