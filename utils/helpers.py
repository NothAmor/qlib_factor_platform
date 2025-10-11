# -*- coding: utf-8 -*-
"""
辅助函数模块
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Union
import logging
from datetime import datetime, timedelta
import re

logger = logging.getLogger(__name__)


def format_number(
    value: Union[int, float, str],
    precision: int = 4,
    percentage: bool = False,
    currency: bool = False
) -> str:
    """
    格式化数字显示
    
    Args:
        value: 数值
        precision: 精度
        percentage: 是否为百分比
        currency: 是否为货币
        
    Returns:
        格式化后的字符串
    """
    try:
        if isinstance(value, str):
            return value
        
        if pd.isna(value) or np.isnan(value):
            return "N/A"
        
        if percentage:
            return f"{value * 100:.{precision}f}%"
        elif currency:
            if abs(value) >= 1e9:
                return f"${value/1e9:.{precision}f}B"
            elif abs(value) >= 1e6:
                return f"${value/1e6:.{precision}f}M"
            elif abs(value) >= 1e3:
                return f"${value/1e3:.{precision}f}K"
            else:
                return f"${value:.{precision}f}"
        else:
            if abs(value) >= 1e9:
                return f"{value/1e9:.{precision}f}B"
            elif abs(value) >= 1e6:
                return f"{value/1e6:.{precision}f}M"
            elif abs(value) >= 1e3:
                return f"{value/1e3:.{precision}f}K"
            else:
                return f"{value:.{precision}f}"
                
    except Exception as e:
        logger.error(f"格式化数字失败: {e}")
        return str(value)


def calculate_returns(
    prices: pd.Series,
    method: str = "simple",
    period: int = 1
) -> pd.Series:
    """
    计算收益率
    
    Args:
        prices: 价格序列
        method: 计算方法 ("simple", "log")
        period: 周期
        
    Returns:
        收益率序列
    """
    try:
        if method == "simple":
            return prices.pct_change(period)
        elif method == "log":
            return np.log(prices / prices.shift(period))
        else:
            raise ValueError(f"不支持的收益率计算方法: {method}")
            
    except Exception as e:
        logger.error(f"计算收益率失败: {e}")
        return pd.Series()


def validate_date_range(
    start_date: str,
    end_date: str,
    date_format: str = "%Y-%m-%d"
) -> bool:
    """
    验证日期范围
    
    Args:
        start_date: 开始日期
        end_date: 结束日期
        date_format: 日期格式
        
    Returns:
        是否有效
    """
    try:
        start = datetime.strptime(start_date, date_format)
        end = datetime.strptime(end_date, date_format)
        
        return start < end
        
    except Exception as e:
        logger.error(f"验证日期范围失败: {e}")
        return False


def normalize_factor_name(factor_name: str) -> str:
    """
    标准化因子名称
    
    Args:
        factor_name: 因子名称
        
    Returns:
        标准化后的因子名称
    """
    try:
        # 移除特殊字符
        normalized = re.sub(r'[^\w]', '_', factor_name)
        
        # 转换为小写
        normalized = normalized.lower()
        
        # 移除开头和结尾的下划线
        normalized = normalized.strip('_')
        
        # 替换多个下划线为单个下划线
        normalized = re.sub(r'_+', '_', normalized)
        
        return normalized
        
    except Exception as e:
        logger.error(f"标准化因子名称失败: {e}")
        return factor_name


def safe_divide(
    numerator: Union[int, float],
    denominator: Union[int, float],
    default: float = 0.0,
    epsilon: float = 1e-12
) -> float:
    """
    安全除法
    
    Args:
        numerator: 分子
        denominator: 分母
        default: 默认值
        epsilon: 极小值
        
    Returns:
        除法结果
    """
    try:
        if abs(denominator) < epsilon:
            return default
        return numerator / denominator
        
    except Exception as e:
        logger.error(f"安全除法失败: {e}")
        return default


def calculate_max_drawdown(values: pd.Series) -> float:
    """
    计算最大回撤
    
    Args:
        values: 净值序列
        
    Returns:
        最大回撤
    """
    try:
        peak = values.expanding().max()
        drawdown = (values - peak) / peak
        return drawdown.min()
        
    except Exception as e:
        logger.error(f"计算最大回撤失败: {e}")
        return 0.0


def calculate_sharpe_ratio(
    returns: pd.Series,
    risk_free_rate: float = 0.0,
    periods_per_year: int = 252
) -> float:
    """
    计算夏普比率
    
    Args:
        returns: 收益率序列
        risk_free_rate: 无风险利率
        periods_per_year: 年化周期数
        
    Returns:
        夏普比率
    """
    try:
        excess_returns = returns - risk_free_rate / periods_per_year
        
        if excess_returns.std() == 0:
            return 0.0
            
        return excess_returns.mean() / excess_returns.std() * np.sqrt(periods_per_year)
        
    except Exception as e:
        logger.error(f"计算夏普比率失败: {e}")
        return 0.0


def calculate_information_ratio(
    excess_returns: pd.Series,
    periods_per_year: int = 252
) -> float:
    """
    计算信息比率
    
    Args:
        excess_returns: 超额收益序列
        periods_per_year: 年化周期数
        
    Returns:
        信息比率
    """
    try:
        if excess_returns.std() == 0:
            return 0.0
            
        return excess_returns.mean() / excess_returns.std() * np.sqrt(periods_per_year)
        
    except Exception as e:
        logger.error(f"计算信息比率失败: {e}")
        return 0.0


def calculate_calmar_ratio(
    returns: pd.Series,
    periods_per_year: int = 252
) -> float:
    """
    计算卡尔玛比率
    
    Args:
        returns: 收益率序列
        periods_per_year: 年化周期数
        
    Returns:
        卡尔玛比率
    """
    try:
        annual_return = (1 + returns).prod() ** (periods_per_year / len(returns)) - 1
        max_drawdown = calculate_max_drawdown((1 + returns).cumprod())
        
        if max_drawdown == 0:
            return 0.0
            
        return annual_return / abs(max_drawdown)
        
    except Exception as e:
        logger.error(f"计算卡尔玛比率失败: {e}")
        return 0.0


def winsorize_series(
    data: pd.Series,
    lower_quantile: float = 0.01,
    upper_quantile: float = 0.99
) -> pd.Series:
    """
    缩尾处理
    
    Args:
        data: 数据序列
        lower_quantile: 下分位数
        upper_quantile: 上分位数
        
    Returns:
        缩尾处理后的序列
    """
    try:
        lower_bound = data.quantile(lower_quantile)
        upper_bound = data.quantile(upper_quantile)
        
        return data.clip(lower_bound, upper_bound)
        
    except Exception as e:
        logger.error(f"缩尾处理失败: {e}")
        return data


def standardize_series(data: pd.Series) -> pd.Series:
    """
    标准化序列
    
    Args:
        data: 数据序列
        
    Returns:
        标准化后的序列
    """
    try:
        mean_val = data.mean()
        std_val = data.std()
        
        if std_val == 0:
            return data - mean_val
            
        return (data - mean_val) / std_val
        
    except Exception as e:
        logger.error(f"标准化序列失败: {e}")
        return data


def neutralize_factor(
    factor_data: pd.DataFrame,
    industry_data: Optional[pd.DataFrame] = None,
    market_cap_data: Optional[pd.DataFrame] = None
) -> pd.DataFrame:
    """
    因子中性化
    
    Args:
        factor_data: 因子数据
        industry_data: 行业数据
        market_cap_data: 市值数据
        
    Returns:
        中性化后的因子数据
    """
    try:
        neutralized_data = factor_data.copy()
        
        # 简单的市场中性化（减去均值）
        for column in factor_data.columns:
            neutralized_data[column] = factor_data[column] - factor_data[column].mean()
        
        return neutralized_data
        
    except Exception as e:
        logger.error(f"因子中性化失败: {e}")
        return factor_data


def calculate_turnover(
    current_positions: pd.Series,
    previous_positions: pd.Series,
    method: str = "count"
) -> float:
    """
    计算换手率
    
    Args:
        current_positions: 当前持仓
        previous_positions: 上期持仓
        method: 计算方法 ("count", "value")
        
    Returns:
        换手率
    """
    try:
        if method == "count":
            # 基于持仓数量的换手率
            current_stocks = set(current_positions.index)
            previous_stocks = set(previous_positions.index)
            
            if len(previous_stocks) == 0:
                return 0.0
                
            changed_stocks = len(current_stocks.symmetric_difference(previous_stocks))
            return changed_stocks / len(previous_stocks)
            
        elif method == "value":
            # 基于持仓价值的换手率
            current_weights = current_positions / current_positions.sum()
            previous_weights = previous_positions / previous_positions.sum()
            
            # 对齐索引
            common_stocks = current_weights.index.intersection(previous_weights.index)
            if len(common_stocks) == 0:
                return 0.0
                
            weight_changes = abs(current_weights[common_stocks] - previous_weights[common_stocks])
            return weight_changes.sum() / 2
            
        else:
            raise ValueError(f"不支持的换手率计算方法: {method}")
            
    except Exception as e:
        logger.error(f"计算换手率失败: {e}")
        return 0.0


def create_trading_dates(
    start_date: str,
    end_date: str,
    freq: str = "D"
) -> pd.DatetimeIndex:
    """
    创建交易日期序列
    
    Args:
        start_date: 开始日期
        end_date: 结束日期
        freq: 频率
        
    Returns:
        交易日期序列
    """
    try:
        dates = pd.date_range(
            start=start_date,
            end=end_date,
            freq=freq
        )
        
        # 过滤掉周末（如果是日线）
        if freq.upper() == "D":
            dates = dates[dates.dayofweek < 5]
        
        return dates
        
    except Exception as e:
        logger.error(f"创建交易日期失败: {e}")
        return pd.DatetimeIndex([])


def merge_dataframes(
    dfs: List[pd.DataFrame],
    on: Union[str, List[str]],
    how: str = "outer",
    sort: bool = True
) -> pd.DataFrame:
    """
    合并多个DataFrame
    
    Args:
        dfs: DataFrame列表
        on: 合并键
        how: 合并方式
        sort: 是否排序
        
    Returns:
        合并后的DataFrame
    """
    try:
        if not dfs:
            return pd.DataFrame()
        
        result = dfs[0]
        
        for df in dfs[1:]:
            result = pd.merge(result, df, on=on, how=how)
        
        if sort and not result.empty:
            if isinstance(result.index, pd.DatetimeIndex):
                result = result.sort_index()
            elif on and isinstance(on, str) and on in result.columns:
                result = result.sort_values(on)
        
        return result
        
    except Exception as e:
        logger.error(f"合并DataFrame失败: {e}")
        return pd.DataFrame()


def clean_data(data: pd.DataFrame) -> pd.DataFrame:
    """
    清理数据
    
    Args:
        data: 原始数据
        
    Returns:
        清理后的数据
    """
    try:
        # 移除完全为空的行和列
        data = data.dropna(how='all').dropna(axis=1, how='all')
        
        # 移除重复行
        data = data.drop_duplicates()
        
        # 如果索引是时间索引，排序
        if isinstance(data.index, pd.DatetimeIndex):
            data = data.sort_index()
        
        return data
        
    except Exception as e:
        logger.error(f"清理数据失败: {e}")
        return data


def validate_factor_data(
    factor_data: pd.DataFrame,
    min_stocks: int = 10,
    min_periods: int = 20
) -> Dict[str, Any]:
    """
    验证因子数据质量
    
    Args:
        factor_data: 因子数据
        min_stocks: 最小股票数
        min_periods: 最小时间周期数
        
    Returns:
        验证结果
    """
    try:
        validation_result = {
            "is_valid": True,
            "errors": [],
            "warnings": []
        }
        
        # 检查数据是否为空
        if factor_data.empty:
            validation_result["is_valid"] = False
            validation_result["errors"].append("因子数据为空")
            return validation_result
        
        # 检查股票数量
        n_stocks = len(factor_data.columns)
        if n_stocks < min_stocks:
            validation_result["is_valid"] = False
            validation_result["errors"].append(f"股票数量不足: {n_stocks} < {min_stocks}")
        
        # 检查时间周期数
        n_periods = len(factor_data)
        if n_periods < min_periods:
            validation_result["is_valid"] = False
            validation_result["errors"].append(f"时间周期数不足: {n_periods} < {min_periods}")
        
        # 检查缺失值
        missing_ratio = factor_data.isnull().sum().sum() / (n_stocks * n_periods)
        if missing_ratio > 0.5:
            validation_result["warnings"].append(f"缺失值比例较高: {missing_ratio:.2%}")
        
        # 检查无穷值
        inf_count = np.isinf(factor_data.values).sum()
        if inf_count > 0:
            validation_result["errors"].append(f"存在无穷值: {inf_count}")
            validation_result["is_valid"] = False
        
        return validation_result
        
    except Exception as e:
        logger.error(f"验证因子数据失败: {e}")
        return {
            "is_valid": False,
            "errors": [str(e)],
            "warnings": []
        }