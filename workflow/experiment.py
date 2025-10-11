# -*- coding: utf-8 -*-
"""
QLib实验管理器
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Union
import logging
from datetime import datetime
import json

# QLib imports
try:
    import qlib
    from qlib.workflow import R
    from qlib.workflow.record_temp import SignalRecord, PortAnaRecord, SigAnaRecord
    from qlib.utils import init_instance_by_config
except ImportError:
    qlib = None
    R = None
    SignalRecord = None
    PortAnaRecord = None
    SigAnaRecord = None

from config import get_settings

logger = logging.getLogger(__name__)


class ExperimentManager:
    """QLib实验管理器"""
    
    def __init__(self, settings=None):
        """
        初始化实验管理器
        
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
            logger.info("QLib实验管理器初始化完成")
    
    def create_experiment(
        self,
        experiment_name: str,
        description: str = "",
        tags: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        创建QLib实验
        
        Args:
            experiment_name: 实验名称
            description: 实验描述
            tags: 实验标签
            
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
                experiment_params = {
                    "experiment_name": experiment_name,
                    "description": description,
                    "tags": tags or [],
                    "created_at": datetime.now().isoformat(),
                    "qlib_version": qlib.__version__ if qlib else "unknown"
                }
                
                R.log_params(experiment_params)
                
                # 设置标签
                if tags:
                    R.set_tags({"experiment_tags": ",".join(tags)})
                
                logger.info(f"QLib实验创建成功: {experiment_name}")
                
                return {
                    "success": True,
                    "experiment_name": experiment_name,
                    "experiment_id": R.get_recorder().id,
                    "message": f"实验 {experiment_name} 创建成功"
                }
                
        except Exception as e:
            logger.error(f"创建QLib实验失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def save_dataset(
        self,
        dataset: pd.DataFrame,
        dataset_name: str,
        dataset_type: str = "factor"
    ) -> Dict[str, Any]:
        """
        保存数据集到实验
        
        Args:
            dataset: 数据集
            dataset_name: 数据集名称
            dataset_type: 数据集类型 (factor, price, etc.)
            
        Returns:
            保存结果
        """
        if not self.qlib_available:
            return {
                "success": False,
                "error": "QLib工作流模块不可用"
            }
        
        try:
            recorder = R.get_recorder()
            
            # 保存数据集
            dataset_path = f"{dataset_type}_{dataset_name}.parquet"
            recorder.log_artifact(
                dataset_path,
                dataset,
                artifact_type="dataset"
            )
            
            # 记录数据集信息
            dataset_info = {
                "dataset_name": dataset_name,
                "dataset_type": dataset_type,
                "dataset_shape": dataset.shape,
                "dataset_columns": list(dataset.columns),
                "saved_at": datetime.now().isoformat()
            }
            
            R.log_params({f"{dataset_type}_dataset": dataset_info})
            
            logger.info(f"数据集保存成功: {dataset_name}")
            
            return {
                "success": True,
                "dataset_name": dataset_name,
                "dataset_path": dataset_path,
                "message": f"数据集 {dataset_name} 保存成功"
            }
            
        except Exception as e:
            logger.error(f"保存数据集失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def save_model(
        self,
        model: Any,
        model_name: str,
        model_type: str = "custom"
    ) -> Dict[str, Any]:
        """
        保存模型到实验
        
        Args:
            model: 模型对象
            model_name: 模型名称
            model_type: 模型类型
            
        Returns:
            保存结果
        """
        if not self.qlib_available:
            return {
                "success": False,
                "error": "QLib工作流模块不可用"
            }
        
        try:
            recorder = R.get_recorder()
            
            # 保存模型
            model_path = f"{model_type}_{model_name}.pkl"
            recorder.save_objects(**{model_path: model})
            
            # 记录模型信息
            model_info = {
                "model_name": model_name,
                "model_type": model_type,
                "saved_at": datetime.now().isoformat()
            }
            
            R.log_params({f"{model_type}_model": model_info})
            
            logger.info(f"模型保存成功: {model_name}")
            
            return {
                "success": True,
                "model_name": model_name,
                "model_path": model_path,
                "message": f"模型 {model_name} 保存成功"
            }
            
        except Exception as e:
            logger.error(f"保存模型失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def log_metrics(
        self,
        metrics: Dict[str, Any],
        step: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        记录指标
        
        Args:
            metrics: 指标字典
            step: 步数
            
        Returns:
            记录结果
        """
        if not self.qlib_available:
            return {
                "success": False,
                "error": "QLib工作流模块不可用"
            }
        
        try:
            if step is not None:
                R.log_metrics(metrics, step=step)
            else:
                R.log_metrics(metrics)
            
            logger.info(f"指标记录成功: {len(metrics)} 个指标")
            
            return {
                "success": True,
                "metrics_count": len(metrics),
                "message": "指标记录成功"
            }
            
        except Exception as e:
            logger.error(f"记录指标失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def log_parameters(
        self,
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        记录参数
        
        Args:
            parameters: 参数字典
            
        Returns:
            记录结果
        """
        if not self.qlib_available:
            return {
                "success": False,
                "error": "QLib工作流模块不可用"
            }
        
        try:
            R.log_params(parameters)
            
            logger.info(f"参数记录成功: {len(parameters)} 个参数")
            
            return {
                "success": True,
                "parameters_count": len(parameters),
                "message": "参数记录成功"
            }
            
        except Exception as e:
            logger.error(f"记录参数失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def create_signal_record(
        self,
        model: Any,
        dataset: Any,
        config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        创建信号记录
        
        Args:
            model: 模型
            dataset: 数据集
            config: 配置
            
        Returns:
            创建结果
        """
        if not self.qlib_available or SignalRecord is None:
            return {
                "success": False,
                "error": "QLib SignalRecord不可用"
            }
        
        try:
            recorder = R.get_recorder()
            
            # 创建信号记录
            sr = SignalRecord(model, dataset, recorder)
            sr.generate()
            
            logger.info("信号记录创建成功")
            
            return {
                "success": True,
                "message": "信号记录创建成功"
            }
            
        except Exception as e:
            logger.error(f"创建信号记录失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def create_analysis_record(
        self,
        config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        创建分析记录
        
        Args:
            config: 配置
            
        Returns:
            创建结果
        """
        if not self.qlib_available or SigAnaRecord is None:
            return {
                "success": False,
                "error": "QLib SigAnaRecord不可用"
            }
        
        try:
            recorder = R.get_recorder()
            
            # 创建分析记录
            sar = SigAnaRecord(recorder, config or {})
            sar.generate()
            
            logger.info("分析记录创建成功")
            
            return {
                "success": True,
                "message": "分析记录创建成功"
            }
            
        except Exception as e:
            logger.error(f"创建分析记录失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def create_portfolio_record(
        self,
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        创建投资组合记录
        
        Args:
            config: 回测配置
            
        Returns:
            创建结果
        """
        if not self.qlib_available or PortAnaRecord is None:
            return {
                "success": False,
                "error": "QLib PortAnaRecord不可用"
            }
        
        try:
            recorder = R.get_recorder()
            
            # 创建投资组合记录
            par = PortAnaRecord(recorder, config)
            par.generate()
            
            logger.info("投资组合记录创建成功")
            
            return {
                "success": True,
                "message": "投资组合记录创建成功"
            }
            
        except Exception as e:
            logger.error(f"创建投资组合记录失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def end_experiment(self) -> Dict[str, Any]:
        """
        结束实验
        
        Returns:
            结束结果
        """
        if not self.qlib_available:
            return {
                "success": False,
                "error": "QLib工作流模块不可用"
            }
        
        try:
            R.end_exp()
            
            logger.info("实验结束成功")
            
            return {
                "success": True,
                "message": "实验结束成功"
            }
            
        except Exception as e:
            logger.error(f"结束实验失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_experiment_info(self) -> Dict[str, Any]:
        """
        获取当前实验信息
        
        Returns:
            实验信息
        """
        if not self.qlib_available:
            return {}
        
        try:
            recorder = R.get_recorder()
            
            return {
                "experiment_id": recorder.id,
                "experiment_name": recorder.name,
                "experiment_uri": recorder.uri,
                "artifact_uri": recorder.artifact_uri
            }
            
        except Exception as e:
            logger.error(f"获取实验信息失败: {e}")
            return {}
    
    def list_experiments(self) -> List[Dict[str, Any]]:
        """
        列出所有实验
        
        Returns:
            实验列表
        """
        if not self.qlib_available:
            return []
        
        try:
            experiments = R.list_experiments()
            
            return [
                {
                    "id": exp.id,
                    "name": exp.name,
                    "creation_time": exp.creation_time,
                    "last_update_time": exp.last_update_time,
                    "uri": exp.uri
                }
                for exp in experiments
            ]
            
        except Exception as e:
            logger.error(f"列出实验失败: {e}")
            return []
    
    def get_experiment_recorders(self, experiment_name: str) -> List[Dict[str, Any]]:
        """
        获取实验的记录器
        
        Args:
            experiment_name: 实验名称
            
        Returns:
            记录器列表
        """
        if not self.qlib_available:
            return []
        
        try:
            exp = R.get_exp(experiment_name)
            if exp:
                recorders = exp.list_recorders()
                
                return [
                    {
                        "id": rec.id,
                        "name": rec.name,
                        "creation_time": rec.creation_time,
                        "uri": rec.uri
                    }
                    for rec in recorders
                ]
            
            return []
            
        except Exception as e:
            logger.error(f"获取实验记录器失败: {e}")
            return []