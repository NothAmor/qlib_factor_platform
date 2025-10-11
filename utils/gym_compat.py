# -*- coding: utf-8 -*-
"""
Gym兼容性模块
提供Gym到Gymnasium的平滑迁移支持
"""

import warnings
import sys
from typing import Any, Optional, Tuple, Dict, Union

try:
    import gymnasium as gym
    GYMNASIUM_AVAILABLE = True
except ImportError:
    try:
        import gym
        GYMNASIUM_AVAILABLE = False
        warnings.warn(
            "Gymnasium is not available, falling back to deprecated Gym. "
            "Please install gymnasium: pip install gymnasium",
            DeprecationWarning,
            stacklevel=2
        )
    except ImportError:
        raise ImportError(
            "Neither gymnasium nor gym is available. "
            "Please install gymnasium: pip install gymnasium"
        )

__all__ = ["make", "spec", "register", "spaces", "Env", "Wrapper"]


def _suppress_gym_warnings():
    """抑制Gym的弃用警告"""
    if not GYMNASIUM_AVAILABLE:
        warnings.filterwarnings("ignore", category=DeprecationWarning, module="gym")


# 初始化时抑制警告
_suppress_gym_warnings()


def make(env_id: str, **kwargs) -> Any:
    """
    创建环境实例
    
    Args:
        env_id: 环境ID
        **kwargs: 额外参数
        
    Returns:
        环境实例
    """
    if GYMNASIUM_AVAILABLE:
        return gym.make(env_id, **kwargs)
    else:
        # 使用旧版Gym API
        env = gym.make(env_id, **kwargs)
        # 包装以提供新API接口
        return _GymToGymnasiumWrapper(env)


def spec(env_id: str) -> Any:
    """
    获取环境规范
    
    Args:
        env_id: 环境ID
        
    Returns:
        环境规范
    """
    if GYMNASIUM_AVAILABLE:
        return gym.spec(env_id)
    else:
        return gym.spec(env_id)


def register(env_id: str, **kwargs) -> None:
    """
    注册环境
    
    Args:
        env_id: 环境ID
        **kwargs: 环境参数
    """
    if GYMNASIUM_AVAILABLE:
        gym.register(env_id, **kwargs)
    else:
        gym.register(env_id, **kwargs)


# 导出spaces模块
if GYMNASIUM_AVAILABLE:
    from gymnasium import spaces
else:
    from gym import spaces


# 导出基础类
if GYMNASIUM_AVAILABLE:
    from gymnasium import Env, Wrapper
else:
    from gym import Env, Wrapper


class _GymToGymnasiumWrapper:
    """
    Gym到Gymnasium的包装器
    提供新API接口以兼容旧版Gym
    """
    
    def __init__(self, env):
        self.env = env
        self.action_space = env.action_space
        self.observation_space = env.observation_space
        self.reward_range = env.reward_range
        self.metadata = getattr(env, 'metadata', {})
        self.spec = getattr(env, 'spec', None)
        self.np_random = getattr(env, 'np_random', None)
    
    def reset(self, seed: Optional[int] = None, options: Optional[Dict] = None) -> Tuple[Any, Dict]:
        """
        重置环境
        
        Args:
            seed: 随机种子
            options: 选项
            
        Returns:
            (观察, 信息)
        """
        if seed is not None:
            self.env.seed(seed)
        
        observation = self.env.reset()
        info = {}
        
        return observation, info
    
    def step(self, action: Any) -> Tuple[Any, float, bool, bool, Dict]:
        """
        执行动作
        
        Args:
            action: 动作
            
        Returns:
            (观察, 奖励, 终止, 截断, 信息)
        """
        observation, reward, done, info = self.env.step(action)
        
        # 旧版Gym没有截断概念，设为False
        terminated = done
        truncated = False
        
        return observation, reward, terminated, truncated, info
    
    def render(self, mode: str = 'human') -> Any:
        """渲染环境"""
        return self.env.render(mode=mode)
    
    def close(self) -> None:
        """关闭环境"""
        self.env.close()
    
    def seed(self, seed: Optional[int] = None) -> Any:
        """设置随机种子"""
        return self.env.seed(seed)
    
    def unwrapped(self) -> Any:
        """获取未包装的环境"""
        return self.env
    
    def __getattr__(self, name: str) -> Any:
        """代理其他属性访问"""
        return getattr(self.env, name)


def get_gym_version() -> str:
    """
    获取Gym版本信息
    
    Returns:
        版本字符串
    """
    if GYMNASIUM_AVAILABLE:
        try:
            import gymnasium
            return f"gymnasium-{gymnasium.__version__}"
        except AttributeError:
            return "gymnasium-unknown"
    else:
        try:
            import gym
            return f"gym-{gym.__version__}"
        except AttributeError:
            return "gym-unknown"


def check_gym_compatibility() -> Dict[str, Any]:
    """
    检查Gym兼容性
    
    Returns:
        兼容性信息字典
    """
    info = {
        "gymnasium_available": GYMNASIUM_AVAILABLE,
        "version": get_gym_version(),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
        "recommendations": []
    }
    
    if not GYMNASIUM_AVAILABLE:
        info["recommendations"].append(
            "建议升级到gymnasium: pip install gymnasium"
        )
        info["recommendations"].append(
            "Gym已弃用，可能在NumPy 2.0+中不兼容"
        )
    
    if sys.version_info >= (3, 9):
        info["recommendations"].append(
            "建议使用Python 3.9+以获得更好的gymnasium支持"
        )
    
    return info


# 模块级别的兼容性检查
def _print_compatibility_warning():
    """打印兼容性警告"""
    compat_info = check_gym_compatibility()
    
    if not compat_info["gymnasium_available"]:
        warnings.warn(
            f"Using deprecated gym ({compat_info['version']}). "
            "Consider upgrading to gymnasium for better NumPy 2.0+ compatibility. "
            "Install with: pip install gymnasium",
            DeprecationWarning,
            stacklevel=3
        )


# 在导入时显示警告（仅在非Gymnasium时）
if not GYMNASIUM_AVAILABLE:
    _print_compatibility_warning()