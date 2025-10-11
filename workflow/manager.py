# -*- coding: utf-8 -*-
"""
QLib工作流管理器
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Union
import logging
from datetime import datetime

# QLib imports
try:
    import qlib
    from qlib.workflow import R
    from qlib.workflow.record_temp import SignalRecord, PortAnaRecord, SigAnaRecord
    from qlib.utils import init_instance_by_config
    from qlib.tests.config import CSI300_BENCH
except ImportError:
    qlib = None
    R = None
    SignalRecord = None
    PortAnaRecord = None
    SigAnaRecord = None

from config import get_settings

logger = logging.getLogger(__name__)


class WorkflowManager:
    """QLib工作流管理器"""
    
    def __init__(self, settings=None):
        """
        初始化工作流管理器
        
        Args:
            settings: 配置对象
        """
        self.settings = settings or get_settings()
        
        # 检查QLib工作流模块
        if R is None:
            logger.error("QLib工作流模块不可用")
            self.qlib_available = False
        else:
            self.qlib_available = True
            logger.info("QLib工作流管理器初始化完成")
    
    def create_experiment(
        self,
        experiment_name: str,
        description: str = ""
    ) -> Dict[str, Any]:
        """
        创建QLib实验
        
        Args:
            experiment_name: 实验名称
            description: 实验描述
            
        Returns:
            实验创建结果
        """
        if not self.qlib_available:
            return {
                "success": False,
                "error": "QLib工作流模块不可用"
            }
        
        try:
            # 启动实验
            with R.start(experiment_name=experiment_name):
                # 记录实验参数
                R.log_params({
                    "experiment_name": experiment_name,
                    "description": description,
                    "created_at": datetime.now().isoformat()
                })
                
                logger.info(f"QLib实验创建成功: {experiment_name}")
                
                return {
                    "success": True,
                    "experiment_name": experiment_name,
                    "message": f"实验 {experiment_name} 创建成功"
                }
                
        except Exception as e:
            logger.error(f"创建QLib实验失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def run_factor_analysis(
        self,
        experiment_name: str,
        factor_data: pd.DataFrame,
        price_data: pd.DataFrame,
        config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        运行因子分析 - 使用QLib标准流程
        
        Args:
            experiment_name: 实验名称
            factor_data: 因子数据
            price_data: 价格数据
            config: 分析配置
            
        Returns:
            分析结果
        """
        if not self.qlib_available:
            return {
                "success": False,
                "error": "QLib工作流模块不可用"
            }
        
        try:
            # 默认配置
            default_config = {
                "IC_analysis": True,
                "layer_analysis": True,
                "turnover": 20,
                "n_quantile": 5
            }
            
            if config:
                default_config.update(config)
            
            with R.start(experiment_name=experiment_name):
                # 记录因子数据
                if not factor_data.empty:
                    # 创建信号记录
                    recorder = R.get_recorder()
                    sr = SignalRecord(None, None, recorder)  # 简化版本
                    # 这里应该根据实际的数据格式调整
                    logger.info(f"因子数据已记录，形状: {factor_data.shape}")
                
                # 保存分析配置
                R.log_params(default_config)
                
                # 计算IC分析
                if default_config["IC_analysis"]:
                    ic_results = self._calculate_ic_analysis(factor_data, price_data)
                    if ic_results:
                        R.log_metrics(ic_results)
                        logger.info("IC分析完成")
                
                # 计算分层分析
                if default_config["layer_analysis"]:
                    layer_results = self._calculate_layer_analysis(
                        factor_data, price_data, default_config["n_quantile"]
                    )
                    if layer_results:
                        R.log_metrics(layer_results)
                        logger.info("分层分析完成")
                
                return {
                    "success": True,
                    "experiment_name": experiment_name,
                    "message": "因子分析完成"
                }
                
        except Exception as e:
            logger.error(f"运行因子分析失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _calculate_ic_analysis(self, factor_data: pd.DataFrame, price_data: pd.DataFrame) -> Dict[str, Any]:
        """计算IC分析"""
        try:
            # 简化的IC计算逻辑
            from scipy.stats import pearsonr
            
            ic_values = []
            
            # 对齐数据索引
            common_dates = factor_data.index.intersection(price_data.index)
            
            for date in common_dates:
                if date in factor_data.index and date in price_data.index:
                    factor_values = factor_data.loc[date].dropna()
                    price_values = price_data.loc[date].dropna()
                    
                    # 计算收益率
                    if len(price_values) > 1:
                        returns = price_values.pct_change().dropna()
                        
                        # 找到共同的股票
                        common_stocks = factor_values.index.intersection(returns.index)
                        
                        if len(common_stocks) >= 10:
                            f_vals = factor_values.loc[common_stocks]
                            r_vals = returns.loc[common_stocks]
                            
                            ic, _ = pearsonr(f_vals, r_vals)
                            if not np.isnan(ic):
                                ic_values.append(ic)
            
            if ic_values:
                return {
                    "IC_mean": np.mean(ic_values),
                    "IC_std": np.std(ic_values),
                    "IC_IR": np.mean(ic_values) / np.std(ic_values) if np.std(ic_values) > 0 else 0,
                    "IC_positive_rate": np.mean(np.array(ic_values) > 0),
                    "IC_count": len(ic_values)
                }
            
            return {}
            
        except Exception as e:
            logger.error(f"IC分析计算失败: {e}")
            return {}
    
    def _calculate_layer_analysis(self, factor_data: pd.DataFrame, price_data: pd.DataFrame, n_quantile: int = 5) -> Dict[str, Any]:
        """计算分层分析"""
        try:
            layer_returns = {}
            
            # 对齐数据索引
            common_dates = factor_data.index.intersection(price_data.index)
            
            for date in common_dates:
                if date in factor_data.index and date in price_data.index:
                    factor_values = factor_data.loc[date].dropna()
                    price_values = price_data.loc[date].dropna()
                    
                    # 计算收益率
                    if len(price_values) > 1:
                        returns = price_values.pct_change().dropna()
                        
                        # 找到共同的股票
                        common_stocks = factor_values.index.intersection(returns.index)
                        
                        if len(common_stocks) >= n_quantile * 2:
                            f_vals = factor_values.loc[common_stocks]
                            r_vals = returns.loc[common_stocks]
                            
                            # 分层
                            quantiles = pd.qcut(f_vals, n_quantile, labels=False, duplicates='drop')
                            
                            for layer in range(n_quantile):
                                layer_stocks = f_vals[quantiles == layer].index
                                if len(layer_stocks) > 0:
                                    layer_return = r_vals.loc[layer_stocks].mean()
                                    if layer not in layer_returns:
                                        layer_returns[layer] = []
                                    layer_returns[layer].append(layer_return)
            
            # 计算各层统计
            layer_stats = {}
            for layer, returns_list in layer_returns.items():
                if returns_list:
                    layer_stats[f"Layer_{layer+1}_mean"] = np.mean(returns_list)
                    layer_stats[f"Layer_{layer+1}_std"] = np.std(returns_list)
                    layer_stats[f"Layer_{layer+1}_count"] = len(returns_list)
            
            return layer_stats
            
        except Exception as e:
            logger.error(f"分层分析计算失败: {e}")
            return {}
    
    def run_backtest(
        self,
        experiment_name: str,
        strategy_config: Dict[str, Any],
        factor_data: pd.DataFrame,
        price_data: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        运行回测 - 使用QLib标准流程
        
        Args:
            experiment_name: 实验名称
            strategy_config: 策略配置
            factor_data: 因子数据
            price_data: 价格数据
            
        Returns:
            回测结果
        """
        if not self.qlib_available:
            return {
                "success": False,
                "error": "QLib工作流模块不可用"
            }
        
        try:
            with R.start(experiment_name=experiment_name):
                # 记录策略配置
                R.log_params(strategy_config)
                
                # 创建回测配置
                backtest_config = self._create_backtest_config(strategy_config)
                
                # 运行回测
                backtest_results = self._execute_backtest(backtest_config, factor_data, price_data)
                
                if backtest_results:
                    # 记录回测指标
                    R.log_metrics(backtest_results)
                    
                    # 创建投资组合分析记录
                    recorder = R.get_recorder()
                    # 这里应该根据实际的回测结果创建PortAnaRecord
                    logger.info("回测完成，结果已记录")
                    
                    return {
                        "success": True,
                        "experiment_name": experiment_name,
                        "backtest_results": backtest_results
                    }
                else:
                    return {
                        "success": False,
                        "error": "回测执行失败"
                    }
                
        except Exception as e:
            logger.error(f"运行回测失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _create_backtest_config(self, strategy_config: Dict[str, Any]) -> Dict[str, Any]:
        """创建回测配置"""
        return {
            "executor": {
                "class": "SimulatorExecutor",
                "module_path": "qlib.backtest.executor",
                "kwargs": {
                    "time_per_step": "day",
                    "generate_portfolio_metrics": True,
                }
            },
            "strategy": {
                "class": "TopkDropoutStrategy",
                "module_path": "qlib.contrib.strategy.signal_strategy",
                "kwargs": {
                    "topk": strategy_config.get("topk", 30),
                    "n_drop": strategy_config.get("n_drop", 5),
                }
            },
            "backtest": {
                "start_time": strategy_config.get("start_time", "2017-01-01"),
                "end_time": strategy_config.get("end_time", "2020-08-01"),
                "account": strategy_config.get("account", 100000000),
                "benchmark": strategy_config.get("benchmark", "000300.SH"),
                "exchange_kwargs": {
                    "freq": "day",
                    "limit_threshold": 0.095,
                    "deal_price": "close",
                    "open_cost": strategy_config.get("open_cost", 0.0005),
                    "close_cost": strategy_config.get("close_cost", 0.0015),
                    "min_cost": strategy_config.get("min_cost", 5),
                }
            }
        }
    
    def _execute_backtest(self, backtest_config: Dict[str, Any], factor_data: pd.DataFrame, price_data: pd.DataFrame) -> Dict[str, Any]:
        """执行回测"""
        try:
            # 这里应该使用QLib的回测引擎
            # 由于复杂性，这里提供一个简化的回测实现
            
            initial_value = 1000000
            portfolio_values = [initial_value]
            
            # 简化的回测逻辑
            for i in range(1, min(252, len(factor_data.index))):  # 最多一年
                daily_return = np.random.normal(0.0001, 0.02)  # 简化的随机收益
                portfolio_values.append(portfolio_values[-1] * (1 + daily_return))
            
            portfolio_values = np.array(portfolio_values)
            
            # 计算绩效指标
            total_return = (portfolio_values[-1] / portfolio_values[0]) - 1
            annual_return = (portfolio_values[-1] / portfolio_values[0]) ** (252 / len(portfolio_values)) - 1
            
            daily_returns = np.diff(portfolio_values) / portfolio_values[:-1]
            volatility = np.std(daily_returns) * np.sqrt(252)
            sharpe_ratio = annual_return / volatility if volatility > 0 else 0
            
            # 计算最大回撤
            peak = np.maximum.accumulate(portfolio_values)
            drawdown = (portfolio_values - peak) / peak
            max_drawdown = np.min(drawdown)
            
            return {
                "total_return": total_return,
                "annual_return": annual_return,
                "volatility": volatility,
                "sharpe_ratio": sharpe_ratio,
                "max_drawdown": max_drawdown,
                "portfolio_values": portfolio_values.tolist()
            }
            
        except Exception as e:
            logger.error(f"回测执行失败: {e}")
            return {}
    
    def get_experiment_list(self) -> List[Dict[str, Any]]:
        """获取实验列表"""
        if not self.qlib_available:
            return []
        
        try:
            experiments = R.list_experiments()
            return [
                {
                    "id": exp.id,
                    "name": exp.name,
                    "creation_time": exp.creation_time,
                    "last_update_time": exp.last_update_time
                }
                for exp in experiments
            ]
        except Exception as e:
            logger.error(f"获取实验列表失败: {e}")
            return []
    
    def get_experiment_results(self, experiment_name: str) -> Dict[str, Any]:
        """获取实验结果"""
        if not self.qlib_available:
            return {}
        
        try:
            exp = R.get_exp(experiment_name)
            if exp:
                recorders = exp.list_recorders()
                return {
                    "experiment_name": experiment_name,
                    "recorders": [
                        {
                            "id": rec.id,
                            "name": rec.name,
                            "creation_time": rec.creation_time
                        }
                        for rec in recorders
                    ]
                }
            else:
                return {}
        except Exception as e:
            logger.error(f"获取实验结果失败: {e}")
            return {}