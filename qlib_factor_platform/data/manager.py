# -*- coding: utf-8 -*-
"""
数据管理模块
"""

import os
import sys
import traceback
import pandas as pd
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional, Union, Tuple, Any
from datetime import datetime, timedelta
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

# QLib imports
try:
    import qlib
    from qlib.constant import REG_CN
    from qlib.data import D
    from qlib.tests.data import GetData
except ImportError:
    qlib = None
    D = None
    GetData = None

# Akshare imports
try:
    import akshare as ak
except ImportError:
    ak = None

from qlib_factor_platform.data.cache import CacheManager
from qlib_factor_platform.config import get_settings

logger = logging.getLogger(__name__)


class DataManager:
    """数据管理器"""
    
    def __init__(self, settings=None):
        """
        初始化数据管理器
        
        Args:
            settings: 配置对象
        """
        self.settings = settings or get_settings()
        self.cache = CacheManager(
            cache_dir=self.settings.cache_dir,
            expire_days=self.settings.data_expire_days
        )
        
        # 初始化QLib
        self._init_qlib()
        
        # 支持的股票池
        self.stock_pools = {
            "沪深300": "000300.SH",
            "中证500": "000905.SH", 
            "中证800": "000906.SH",
            "中证1000": "000852.SH",
            "创业板指": "399006.SZ",
            "科创50": "000688.SH",
            "全A股": "all"
        }
        
        # 数据字段映射
        self.field_mapping = {
            "open": "$open",
            "high": "$high", 
            "low": "$low",
            "close": "$close",
            "volume": "$volume",
            "vwap": "$vwap",
            "amount": "$amount"
        }

        # Akshare字段映射
        self.akshare_field_mapping = {
            "开盘": "open",
            "最高": "high",
            "最低": "low",
            "收盘": "close",
            "成交量": "volume",
            "成交额": "amount",
            "振幅": "amplitude",
            "涨跌幅": "pct_chg",
            "涨跌额": "change",
            "换手率": "turnover"
        }
    
    def get_cache_info(self) -> Dict[str, Any]:
        """获取缓存信息
        
        Returns:
            Dict[str, Any]: 包含以下信息的字典:
                - cache_count (int): 缓存文件数量
                - total_size_mb (float): 缓存总大小（MB）
                - expired_count (int): 过期文件数量
        """
        cache_info = self.cache.get_cache_info()
        # 确保返回的字典包含所有必需的键
        return {
            "cache_count": cache_info.get("cache_count", 0),
            "total_size_mb": cache_info.get("total_size_mb", 0.0),
            "expired_count": cache_info.get("expired_count", 0)
        }
    
    def get_stock_data_from_akshare(self, symbol: str, start_date: str, end_date: str, adjust: str = "qfq") -> pd.DataFrame:
        """
        从Akshare获取股票数据
        
        Args:
            symbol: 股票代码
            start_date: 开始日期，格式：YYYYMMDD
            end_date: 结束日期，格式：YYYYMMDD
            adjust: 复权方式，可选：qfq（前复权）、hfq（后复权）、None（不复权）
            
        Returns:
            DataFrame: 股票数据，包含开盘价、最高价、最低价、收盘价等信息
        """
        try:
            # 从缓存获取数据
            cache_key = f"stock_data_{symbol}_{start_date}_{end_date}_{adjust}"
            cached_data = self.cache.get(cache_key)
            if cached_data is not None:
                return cached_data

            # 如果缓存中没有，从Akshare获取数据
            if ak is None:
                raise ImportError("Akshare未安装，请先安装: pip install akshare")
            
            # 清理股票代码 - 正确去除.SH或.SZ后缀
            if symbol.endswith('.SH'):
                clean_symbol = symbol.replace('.SH', '')
            elif symbol.endswith('.SZ'):
                clean_symbol = symbol.replace('.SZ', '')
            else:
                clean_symbol = symbol
            
            # 获取数据 - 使用最新的Akshare API
            df = ak.stock_zh_a_hist(
                symbol=clean_symbol, 
                period="daily",
                start_date=start_date,
                end_date=end_date,
                adjust=adjust
            )
            
            if df.empty:
                logger.warning(f"Akshare返回空数据: {symbol}")
                return pd.DataFrame()
            
            # 标准化列名映射
            column_mapping = {
                '日期': 'date',
                '开盘': 'open',
                '最高': 'high',
                '最低': 'low',
                '收盘': 'close',
                '成交量': 'volume',
                '成交额': 'amount',
                '振幅': 'amplitude',
                '涨跌幅': 'pct_chg',
                '涨跌额': 'change',
                '换手率': 'turnover'
            }
            
            # 重命名列
            df = df.rename(columns=column_mapping)
            
            # 确保date列存在并设置为索引
            if 'date' in df.columns:
                df['date'] = pd.to_datetime(df['date'])
                df = df.set_index('date')
            
            # 缓存数据
            self.cache.set(cache_key, df)
            
            logger.info(f"成功从Akshare获取{symbol}数据: 形状={df.shape}")
            return df
            
        except Exception as e:
            logger.error(f"获取股票{symbol}数据失败: {str(e)}")
            return pd.DataFrame()
    
    def _init_qlib(self):
        """初始化QLib"""
        if qlib is None:
            logger.error("QLib未安装，请先安装: pip install qlib")
            return False
        
        try:
            # 确保数据目录存在
            provider_uri = Path(self.settings.qlib_provider_uri).expanduser()
            provider_uri.mkdir(parents=True, exist_ok=True)
            
            # 检查数据目录内容
            features_dir = provider_uri / "features"
            calendars_dir = provider_uri / "calendars"
            instruments_dir = provider_uri / "instruments"
            
            logger.info(f"QLib数据目录: {provider_uri}")
            logger.info(f"Features目录存在: {features_dir.exists()}")
            logger.info(f"Calendars目录存在: {calendars_dir.exists()}")
            logger.info(f"Instruments目录存在: {instruments_dir.exists()}")
            
            # 如果数据目录为空，下载数据
            if not features_dir.exists() or not any(features_dir.glob("**/*")):
                logger.info("QLib数据不存在或为空，开始下载...")
                self._download_qlib_data()
            else:
                logger.info("QLib数据已存在，跳过下载")
            
            # 初始化QLib
            qlib.init(
                provider_uri=str(provider_uri),
                region=REG_CN,
                expression_cache=None,
                logging_level="INFO",
                auto_mount=True
            )
            
            # 验证QLib是否正确初始化
            if D is not None:
                try:
                    # 测试获取交易日历 - 使用数据范围内的日期
                    calendar = D.calendar(start_time="2020-01-01", end_time="2020-01-10")
                    logger.info(f"QLib初始化成功，获取到{len(calendar)}个交易日")
                    return True
                except Exception as test_e:
                    logger.warning(f"QLib初始化后测试失败: {test_e}")
                    return False
            else:
                logger.error("QLib初始化后D对象不可用")
                return False
            
        except Exception as e:
            logger.error(f"QLib初始化失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            return False
    
    def _download_qlib_data(self):
        """下载QLib数据"""
        try:
            # 直接从GetData下载
            if GetData is None:
                logger.error("GetData不可用")
                return
            
            provider_uri = Path(self.settings.qlib_provider_uri).expanduser()
            provider_uri.mkdir(parents=True, exist_ok=True)
            
            # 使用GetData下载基础数据
            data_loader = GetData()
            
            # 下载日线数据
            data_loader.qlib_data(
                target_dir=str(provider_uri),
                region=REG_CN,
                delete_old=False,
                exists_skip=True
            )
            
            # 创建或清空features_cache目录
            features_cache = provider_uri / "features_cache"
            features_cache.mkdir(parents=True, exist_ok=True)
            
            logger.info("QLib数据下载完成，数据目录：%s", str(provider_uri))
            
        except Exception as e:
            logger.error(f"下载QLib数据失败: {str(e)}")
            logger.error(f"错误详情: {traceback.format_exc()}")
    
    def get_stock_list(self, pool: str = "全A股") -> List[str]:
        """
        获取股票列表
        
        Args:
            pool: 股票池名称
            
        Returns:
            股票代码列表
        """
        cache_key = f"stock_list_{pool}"
        
        # 尝试从缓存获取
        cached_data = self.cache.get(cache_key, "data")
        if cached_data is not None:
            return cached_data.tolist()
        
        stock_list = []
        
        try:
            if pool == "全A股":
                # 先尝试使用akshare获取
                try:
                    if ak is not None:
                        # 获取A股列表 - 使用最新的Akshare API
                        stock_df = ak.stock_info_a_code_name()
                        if not stock_df.empty and 'code' in stock_df.columns:
                            stock_list = [
                                f"{code}.SH" if str(code).startswith(("6", "9")) else f"{code}.SZ"
                                for code in stock_df['code']
                            ]
                            logger.info(f"从Akshare获取到{len(stock_list)}只股票")
                except Exception as e:
                    logger.warning(f"使用Akshare获取股票列表失败: {e}")
                
                # 如果Akshare失败，尝试使用QLib
                if not stock_list:
                    try:
                        if D is not None and self._init_qlib():
                            instruments = D.instruments(market="all")
                            stock_list = [inst for inst in instruments if inst.startswith(('00', '30', '60', '68'))]
                            logger.info(f"从QLib获取到{len(stock_list)}只股票")
                    except Exception as e:
                        logger.warning(f"使用QLib获取股票列表失败: {e}")
            else:
                # 获取指数成分股
                index_code = self.stock_pools.get(pool)
                if index_code:
                    try:
                        if ak is not None:
                            # 使用Akshare获取指数成分股
                            clean_index_code = index_code.replace('.SH', '').replace('.SZ', '')
                            index_df = ak.index_stock_cons(symbol=clean_index_code)
                            if not index_df.empty and '品种代码' in index_df.columns:
                                stock_list = [
                                    f"{code}.SH" if str(code).startswith('6') else f"{code}.SZ"
                                    for code in index_df['品种代码']
                                ]
                                logger.info(f"从Akshare获取{pool}成分股{len(stock_list)}只")
                    except Exception as e:
                        logger.warning(f"使用Akshare获取{pool}成分股失败: {e}")
                    
                    # 如果Akshare失败，尝试使用QLib
                    if not stock_list:
                        try:
                            if D is not None and self._init_qlib():
                                if index_code.endswith('.SH'):
                                    market = 'SH'
                                else:
                                    market = 'SZ'
                                instruments = D.instruments(market=market)
                                stock_list = list(instruments)
                                logger.info(f"从QLib获取{pool}成分股{len(stock_list)}只")
                        except Exception as e:
                            logger.warning(f"使用QLib获取{pool}成分股失败: {e}")
            
            if stock_list:
                # 缓存结果
                stock_series = pd.Series(stock_list)
                self.cache.set(cache_key, stock_series, "data", f"{pool}股票列表")
                logger.info(f"成功获取{pool}股票列表: {len(stock_list)}只")
            else:
                logger.warning(f"未能获取到{pool}股票列表")
            
            return stock_list
            
        except Exception as e:
            logger.error(f"获取股票列表失败: {e}")
            return []
    
    def get_stock_info(self, symbol: str) -> Dict[str, Any]:
        """
        获取股票基本信息
        
        Args:
            symbol: 股票代码
            
        Returns:
            股票信息字典
        """
        cache_key = f"stock_info_{symbol}"
        
        # 尝试从缓存获取
        cached_data = self.cache.get(cache_key, "data")
        if cached_data is not None:
            return cached_data.to_dict()
        
        try:
            if ak is not None:
                # 使用akshare获取股票信息
                if symbol.endswith('.SH'):
                    ak_symbol = symbol.replace('.SH', '')
                    info = ak.stock_individual_info_em(symbol=ak_symbol)
                elif symbol.endswith('.SZ'):
                    ak_symbol = symbol.replace('.SZ', '')
                    info = ak.stock_individual_info_em(symbol=ak_symbol)
                else:
                    info = pd.DataFrame()
                
                if not info.empty:
                    info_dict = dict(zip(info['item'], info['value']))
                    # 缓存结果
                    info_series = pd.Series(info_dict)
                    self.cache.set(cache_key, info_series, "data", f"{symbol}股票信息")
                    return info_dict
            
        except Exception as e:
            logger.error(f"获取股票信息失败 {symbol}: {e}")
        
        return {}
    
    def get_price_data(
        self,
        symbols: Union[str, List[str]],
        start_date: str,
        end_date: str,
        freq: str = "day",
        fields: Optional[List[str]] = None,
        adjust: str = "qfq"
    ) -> pd.DataFrame:
        """
        获取价格数据 - 使用QLib框架
        
        Args:
            symbols: 股票代码或代码列表
            start_date: 开始日期
            end_date: 结束日期
            freq: 频率 (day, week, month)
            fields: 字段列表
            adjust: 复权方式 (qfq, hfq, none)
            
        Returns:
            价格数据DataFrame
        """
        if isinstance(symbols, str):
            symbols = [symbols]
        
        if fields is None:
            fields = ["open", "high", "low", "close", "volume", "vwap"]
        
        # 生成缓存键
        symbols_str = "_".join(sorted(symbols))
        fields_str = "_".join(fields)
        cache_key = f"price_data_{symbols_str}_{start_date}_{end_date}_{freq}_{fields_str}_{adjust}"
        
        # 尝试从缓存获取
        cached_data = self.cache.get(cache_key, "data")
        if cached_data is not None:
            return cached_data
        
        try:
            # 确保QLib已初始化
            if D is None:
                logger.error("QLib数据接口未初始化")
                return pd.DataFrame()

            # 转换股票代码格式为QLib期望的格式
            qlib_symbols = []
            for symbol in symbols:
                if symbol.endswith('.SH'):
                    qlib_symbols.append('SH' + symbol[:-3])
                elif symbol.endswith('.SZ'):
                    qlib_symbols.append('SZ' + symbol[:-3])
                else:
                    qlib_symbols.append(symbol)

            # 使用QLib字段映射
            qlib_fields = [self.field_mapping.get(field, field) for field in fields]

            # 首先尝试使用QLib获取数据
            logger.info(f"使用QLib获取数据: {len(qlib_symbols)}只股票, {len(qlib_fields)}个字段")
            data = pd.DataFrame()
            column_mapping = {}

            # 尝试从QLib获取数据
            try:
                qlib_data = D.features(
                    instruments=qlib_symbols,
                    fields=qlib_fields,
                    start_time=start_date,
                    end_date=end_date,
                    freq=freq
                )
                
                if not qlib_data.empty:
                    data = qlib_data
                    # 重命名列为标准字段名
                    for field, qlib_field in zip(fields, qlib_fields):
                        if qlib_field in data.columns:
                            column_mapping[qlib_field] = field
                else:
                    raise ValueError("QLib返回空数据")
                
            except Exception as e:
                logger.warning(f"QLib获取数据失败，切换到Akshare: {str(e)}")
                # 如果QLib失败，尝试使用Akshare
                all_data = []
                for symbol in symbols:
                    try:
                        symbol_data = self.get_stock_data_from_akshare(
                            symbol=symbol,
                            start_date=start_date.replace('-', ''),
                            end_date=end_date.replace('-', ''),
                            adjust=adjust
                        )
                        if not symbol_data.empty:
                            # 确保数据包含所有需要的字段
                            for field in fields:
                                if field not in symbol_data.columns:
                                    symbol_data[field] = np.nan
                            
                            # 只保留需要的字段
                            available_fields = [field for field in fields if field in symbol_data.columns]
                            symbol_data = symbol_data[available_fields + ['date'] if 'date' in symbol_data.columns else available_fields]
                            
                            # 添加symbol列并重置索引
                            symbol_data = symbol_data.reset_index()
                            symbol_data['symbol'] = symbol
                            all_data.append(symbol_data)
                    except Exception as ex:
                        logger.error(f"Akshare获取{symbol}数据失败: {str(ex)}")
                        continue
                
                if all_data:
                    data = pd.concat(all_data, ignore_index=True)
                    # 设置多级索引 (symbol, date) 如果有date列
                    if 'date' in data.columns:
                        data = data.set_index(['symbol', 'date'])
                    else:
                        data = data.set_index('symbol')

            # 重命名列（如果需要）
            if column_mapping and not data.empty:
                data = data.rename(columns=column_mapping)
            
            # 确保数据非空
            if data.empty:
                logger.warning("所有数据源都返回空数据")
                return pd.DataFrame()
            
            # 缓存结果
            self.cache.set(cache_key, data, "data", f"QLib价格数据_{len(symbols)}只股票")
            
            logger.info(f"成功获取QLib数据: 形状={data.shape}")
            return data
            
        except Exception as e:
            logger.error(f"获取QLib价格数据失败: {e}")
            return pd.DataFrame()
    
    def get_index_data(
        self,
        index_code: str,
        start_date: str,
        end_date: str,
        freq: str = "day"
    ) -> pd.DataFrame:
        """
        获取指数数据
        
        Args:
            index_code: 指数代码
            start_date: 开始日期
            end_date: 结束日期
            freq: 频率
            
        Returns:
            指数数据
        """
        cache_key = f"index_data_{index_code}_{start_date}_{end_date}_{freq}"
        
        # 尝试从缓存获取
        cached_data = self.cache.get(cache_key, "data")
        if cached_data is not None:
            return cached_data
        
        try:
            if ak is not None:
                # 使用akshare获取指数数据
                if index_code.endswith('.SH'):
                    ak_symbol = index_code.replace('.SH', '')
                    data = ak.stock_zh_index_daily_em(symbol=ak_symbol)
                elif index_code.endswith('.SZ'):
                    ak_symbol = index_code.replace('.SZ', '')
                    data = ak.stock_zh_index_daily_em(symbol=ak_symbol)
                else:
                    data = pd.DataFrame()
                
                if not data.empty:
                    data['date'] = pd.to_datetime(data['date'])
                    data = data.set_index('date')
                    data = data[(data.index >= start_date) & (data.index <= end_date)]
                    
                    # 标准化列名
                    column_mapping = {
                        'open': 'open',
                        'high': 'high', 
                        'low': 'low',
                        'close': 'close',
                        'volume': 'volume'
                    }
                    data = data.rename(columns=column_mapping)
                    
                    # 缓存结果
                    self.cache.set(cache_key, data, "data", f"指数数据_{index_code}")
                    
                    return data
            
        except Exception as e:
            logger.error(f"获取指数数据失败 {index_code}: {e}")
        
        return pd.DataFrame()
    
    def validate_data(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        验证数据质量
        
        Args:
            data: 数据DataFrame
            
        Returns:
            验证结果
        """
        if data.empty:
            return {
                "is_valid": False,
                "error": "数据为空",
                "missing_rate": 1.0,
                "completeness": 0.0
            }
        
        try:
            # 计算缺失率
            missing_rate = data.isnull().sum().sum() / (len(data) * len(data.columns))
            completeness = 1 - missing_rate
            
            # 检查时间连续性
            if isinstance(data.index, pd.DatetimeIndex):
                date_gaps = data.index.to_series().diff().dt.days
                max_gap = date_gaps.max() if len(date_gaps) > 1 else 0
            else:
                max_gap = 0
            
            # 检查异常值
            numeric_cols = data.select_dtypes(include=[np.number]).columns
            outlier_count = 0
            for col in numeric_cols:
                Q1 = data[col].quantile(0.25)
                Q3 = data[col].quantile(0.75)
                IQR = Q3 - Q1
                outliers = ((data[col] < (Q1 - 1.5 * IQR)) | (data[col] > (Q3 + 1.5 * IQR))).sum()
                outlier_count += outliers
            
            # 判断数据质量
            is_valid = completeness > 0.8 and max_gap <= 7  # 至少80%完整，最大间隔7天
            
            return {
                "is_valid": is_valid,
                "missing_rate": round(missing_rate, 4),
                "completeness": round(completeness, 4),
                "max_gap_days": int(max_gap) if not pd.isna(max_gap) else 0,
                "outlier_count": int(outlier_count),
                "data_shape": data.shape,
                "date_range": f"{data.index.min()} to {data.index.max()}" if not data.empty else "N/A"
            }
            
        except Exception as e:
            logger.error(f"数据验证失败: {e}")
            return {
                "is_valid": False,
                "error": str(e),
                "missing_rate": 1.0,
                "completeness": 0.0
            }
    
    def get_trading_dates(self, start_date: str, end_date: str) -> List[str]:
        """
        获取交易日期
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            交易日期列表
        """
        cache_key = f"trading_dates_{start_date}_{end_date}"
        
        # 尝试从缓存获取
        cached_data = self.cache.get(cache_key, "data")
        if cached_data is not None:
            return cached_data.tolist()
        
        try:
            if D is not None:
                # 使用QLib获取交易日历
                calendar = D.calendar(start_time=start_date, end_time=end_date)
                trading_dates = [date.strftime('%Y-%m-%d') for date in calendar]
                
                # 缓存结果
                dates_series = pd.Series(trading_dates)
                self.cache.set(cache_key, dates_series, "data", f"交易日历_{len(trading_dates)}天")
                
                return trading_dates
            
        except Exception as e:
            logger.error(f"获取交易日期失败: {e}")
        
        return []
    
    def batch_download_data(
        self,
        symbols: List[str],
        start_date: str,
        end_date: str,
        max_workers: int = 4
    ) -> Dict[str, pd.DataFrame]:
        """
        批量下载数据
        
        Args:
            symbols: 股票代码列表
            start_date: 开始日期
            end_date: 结束日期
            max_workers: 最大并发数
            
        Returns:
            股票数据字典
        """
        results = {}
        
        def download_single(symbol):
            try:
                data = self.get_price_data(symbol, start_date, end_date)
                return symbol, data
            except Exception as e:
                logger.error(f"下载 {symbol} 数据失败: {e}")
                return symbol, pd.DataFrame()
        
        # 使用线程池并发下载
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(download_single, symbol) for symbol in symbols]
            
            for future in as_completed(futures):
                symbol, data = future.result()
                if not data.empty:
                    results[symbol] = data
        
        logger.info(f"批量下载完成，成功获取 {len(results)}/{len(symbols)} 只股票数据")
        return results
    
    def clear_cache(self, cache_type: Optional[str] = None, expired_only: bool = False):
        """清理缓存"""
        if expired_only:
            return self.cache.clear_expired()
        elif cache_type:
            # 清理特定类型的缓存
            if hasattr(self.cache, 'clear_by_type'):
                return self.cache.clear_by_type(cache_type)
            else:
                # 如果没有按类型清理的方法，清理所有缓存
                return self.cache.clear_all()
        else:
            return self.cache.clear_all()

    def _get_qlib_data_optimized(
        self,
        instruments: List[str],
        fields: List[str],
        start_date: str,
        end_date: str,
        freq: str = "day"
    ) -> pd.DataFrame:
        """
        优化的QLib数据获取方法

        Args:
            instruments: 股票代码列表
            fields: 字段列表
            start_date: 开始日期
            end_date: 结束日期
            freq: 频率

        Returns:
            DataFrame: QLib数据
        """
        try:
            # 确保QLib已正确初始化
            if D is None:
                raise ValueError("QLib D接口未初始化")

            # 使用QLib字段映射
            qlib_fields = [self.field_mapping.get(field, field) for field in fields]

            # 分批获取数据以避免内存问题
            batch_size = 100  # 每批处理100只股票
            all_data = []

            for i in range(0, len(instruments), batch_size):
                batch_instruments = instruments[i:i + batch_size]

                logger.info(f"获取第 {i//batch_size + 1} 批数据，股票数量: {len(batch_instruments)}")

                try:
                    # 获取这批数据
                    batch_data = D.features(
                        instruments=batch_instruments,
                        fields=qlib_fields,
                        start_time=start_date,
                        end_time=end_date,
                        freq=freq
                    )

                    if not batch_data.empty:
                        all_data.append(batch_data)
                        logger.info(f"第 {i//batch_size + 1} 批数据获取成功，形状: {batch_data.shape}")
                    else:
                        logger.warning(f"第 {i//batch_size + 1} 批数据为空")

                except Exception as batch_e:
                    logger.error(f"第 {i//batch_size + 1} 批数据获取失败: {batch_e}")
                    continue

            if all_data:
                # 合并所有批次数据
                combined_data = pd.concat(all_data, axis=0)

                # 重命名列名为标准字段名
                column_mapping = {}
                for field, qlib_field in zip(fields, qlib_fields):
                    if qlib_field in combined_data.columns:
                        column_mapping[qlib_field] = field

                if column_mapping:
                    combined_data = combined_data.rename(columns=column_mapping)

                logger.info(f"QLib数据合并完成，最终形状: {combined_data.shape}")
                return combined_data
            else:
                logger.warning("所有批次数据都为空")
                return pd.DataFrame()

        except Exception as e:
            logger.error(f"QLib数据获取失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            return pd.DataFrame()

    def is_qlib_available(self) -> bool:
        """
        检查QLib数据是否可用

        Returns:
            bool: QLib数据是否可用
        """
        try:
            if qlib is None or D is None:
                return False

            # 检查是否能获取交易日历 - 使用数据范围内的日期
            calendar = D.calendar(start_time="2020-01-01", end_time="2020-01-05")
            return len(calendar) > 0

        except Exception as e:
            logger.warning(f"QLib可用性检查失败: {e}")
            return False

    def get_qlib_data_source_info(self) -> Dict[str, Any]:
        """
        获取QLib数据源信息

        Returns:
            Dict[str, Any]: 数据源信息
        """
        info = {
            "qlib_installed": qlib is not None,
            "d_interface_available": D is not None,
            "data_dir": str(Path(self.settings.qlib_provider_uri).expanduser()),
            "data_available": False,
            "instrument_count": 0,
            "trading_days_count": 0
        }

        try:
            if self.is_qlib_available():
                # 获取交易日历 - 使用数据范围内的日期
                calendar = D.calendar(start_time="2020-01-01", end_time="2020-12-31")
                info["trading_days_count"] = len(calendar)

                # 获取股票列表
                try:
                    instruments = D.instruments(market="all")
                    info["instrument_count"] = len(instruments)
                except:
                    pass

                info["data_available"] = True

        except Exception as e:
            logger.warning(f"获取QLib数据源信息失败: {e}")

        return info