# -*- coding: utf-8 -*-
"""
数据管理页面
"""

import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import time

from qlib_factor_platform.data import DataManager
from qlib_factor_platform.config import get_settings


def show_data_page():
    """显示数据管理页面"""
    st.markdown('<h1 class="main-header">📈 数据管理</h1>', unsafe_allow_html=True)
    
    # 初始化数据管理器
    if 'data_manager' not in st.session_state:
        st.session_state.data_manager = DataManager()
    
    data_manager = st.session_state.data_manager
    
    # 侧边栏配置
    with st.sidebar:
        st.markdown("### ⚙️ 数据配置")
        
        # 股票池选择
        stock_pool = st.selectbox(
            "选择股票池",
            ["沪深300", "中证500", "中证800", "中证1000", "创业板指", "科创50", "全A股"],
            index=0,
            key="data_stock_pool"
        )
        
        # 时间范围选择 - 限制在QLib数据范围内
        time_range = st.selectbox(
            "时间范围",
            ["近1个月", "近3个月", "近6个月", "近1年", "自定义", "QLib数据范围（推荐）"],
            index=5,  # 默认选择QLib数据范围
            key="data_time_range"
        )

        if time_range == "自定义":
            col1, col2 = st.columns(2)
            with col1:
                start_date = st.date_input("开始日期", datetime(2020, 1, 1))  # 默认从2020年开始
            with col2:
                end_date = st.date_input("结束日期", datetime(2020, 9, 25))   # 默认到数据结束日期
        elif time_range == "QLib数据范围（推荐）":
            start_date = datetime(2020, 1, 1)
            end_date = datetime(2020, 9, 25)
        else:
            # 基于数据结束日期计算时间范围
            end_date = datetime(2020, 9, 25)
            if time_range == "近1个月":
                start_date = end_date - timedelta(days=30)
            elif time_range == "近3个月":
                start_date = end_date - timedelta(days=90)
            elif time_range == "近6个月":
                start_date = end_date - timedelta(days=180)
            elif time_range == "近1年":
                start_date = end_date - timedelta(days=365)
        
        # 数据频率
        freq = st.selectbox("数据频率", ["日线", "周线", "月线"], index=0, key="data_freq")
        freq_map = {"日线": "day", "周线": "week", "月线": "month"}
        
        # 字段选择
        st.markdown("### 📊 数据字段")
        fields = st.multiselect(
            "选择字段",
            ["开盘价", "最高价", "最低价", "收盘价", "成交量", "成交额", "VWAP"],
            default=["收盘价", "成交量"]
        )
        
        field_map = {
            "开盘价": "open",
            "最高价": "high", 
            "最低价": "low",
            "收盘价": "close",
            "成交量": "volume",
            "成交额": "amount",
            "VWAP": "vwap"
        }
    
    # 主要内容区域
    tab1, tab2, tab3, tab4 = st.tabs(["📊 数据获取", "🔍 数据预览", "✅ 数据验证", "💾 缓存管理"])
    
    with tab1:
        show_data_fetching(data_manager, stock_pool, start_date, end_date, freq_map[freq], [field_map[f] for f in fields])
    
    with tab2:
        show_data_preview(data_manager)
    
    with tab3:
        show_data_validation(data_manager)
    
    with tab4:
        show_cache_management(data_manager)


def show_data_fetching(data_manager, stock_pool, start_date, end_date, freq, fields):
    """显示数据获取界面"""
    st.markdown("### 📊 数据获取")
    
    # 获取股票列表
    stock_list = data_manager.get_stock_list(stock_pool)
    
    col1, col2, col3 = st.columns([2, 1, 1])
    
    with col1:
        st.markdown(f"**股票池**: {stock_pool}")
        st.markdown(f"**股票数量**: {len(stock_list)}")
        st.markdown(f"**时间范围**: {start_date} 至 {end_date}")
        st.markdown(f"**数据频率**: {freq}")
        st.markdown(f"**选择字段**: {', '.join(fields)}")
    
    with col2:
        if st.button("🚀 开始获取数据", type="primary", width='stretch'):
            if not fields:
                st.error("请至少选择一个数据字段")
                return
            
            if not stock_list:
                st.error("股票列表为空")
                return
            
            # 显示进度条
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            try:
                # 选择部分股票进行演示（避免数据量过大）
                sample_stocks = stock_list[:10] if len(stock_list) > 10 else stock_list
                
                status_text.text("正在获取数据...")
                progress_bar.progress(20)
                
                # 获取价格数据
                price_data = data_manager.get_price_data(
                    symbols=sample_stocks,
                    start_date=start_date.strftime('%Y-%m-%d'),
                    end_date=end_date.strftime('%Y-%m-%d'),
                    freq=freq,
                    fields=fields
                )
                
                progress_bar.progress(60)
                status_text.text("数据处理中...")
                
                if not price_data.empty:
                    # 保存到会话状态
                    st.session_state.current_data = price_data
                    st.session_state.data_info = {
                        "stock_pool": stock_pool,
                        "stocks": sample_stocks,
                        "start_date": start_date.strftime('%Y-%m-%d'),
                        "end_date": end_date.strftime('%Y-%m-%d'),
                        "freq": freq,
                        "fields": fields
                    }
                    
                    progress_bar.progress(100)
                    status_text.text("数据获取完成！")
                    
                    st.success(f"成功获取 {len(sample_stocks)} 只股票的数据")
                    st.balloons()
                else:
                    st.error("数据获取失败")
                
            except Exception as e:
                st.error(f"数据获取过程中发生错误: {str(e)}")
                progress_bar.empty()
                status_text.empty()
    
    with col3:
        if st.button("🔄 重置", width='stretch'):
            if 'current_data' in st.session_state:
                del st.session_state.current_data
            if 'data_info' in st.session_state:
                del st.session_state.data_info
            st.rerun()
    
    # 显示已获取的数据信息
    if 'current_data' in st.session_state:
        data = st.session_state.current_data
        info = st.session_state.data_info
        
        st.markdown("---")
        st.markdown("### 📋 当前数据信息")
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("数据行数", f"{len(data):,}")
        
        with col2:
            st.metric("数据列数", len(data.columns))
        
        with col3:
            st.metric("股票数量", len(info['stocks']))
        
        with col4:
            if isinstance(data.index, pd.DatetimeIndex):
                date_range = f"{data.index.min().date()} 至 {data.index.max().date()}"
            else:
                date_range = "N/A"
            st.metric("时间跨度", date_range)


def show_data_preview(data_manager):
    """显示数据预览"""
    st.markdown("### 🔍 数据预览")
    
    if 'current_data' not in st.session_state:
        st.info("请先在'数据获取'页面获取数据")
        return
    
    data = st.session_state.current_data
    info = st.session_state.data_info
    
    # 数据概览
    st.markdown("#### 📊 数据概览")
    
    col1, col2 = st.columns([1, 3])
    
    with col1:
        st.markdown("**基本信息**")
        st.text(f"股票池: {info['stock_pool']}")
        st.text(f"股票数: {len(info['stocks'])}")
        st.text(f"时间范围: {info['start_date']} 至 {info['end_date']}")
        st.text(f"频率: {info['freq']}")
        st.text(f"字段: {', '.join(info['fields'])}")
    
    with col2:
        # 显示数据形状
        st.markdown("**数据统计**")
        st.text(f"数据形状: {data.shape}")
        st.text(f"内存使用: {data.memory_usage(deep=True).sum() / 1024 / 1024:.2f} MB")
        
        # 缺失值统计
        missing_stats = data.isnull().sum()
        if missing_stats.sum() > 0:
            st.text(f"缺失值: {missing_stats.sum()} ({missing_stats.sum()/data.size*100:.2f}%)")
        else:
            st.text("缺失值: 0 (0.00%)")
    
    # 数据表格预览
    st.markdown("#### 📋 数据预览")
    
    # 选择股票查看
    selected_stock = st.selectbox(
        "选择股票查看详细数据",
        options=info['stocks'],
        index=0,
        key="data_preview_stock_select"
    )
    
    if selected_stock in data.columns.get_level_values(0):
        stock_data = data[selected_stock]
        
        # 显示前10行数据
        st.dataframe(stock_data.head(10), width='stretch')
        
        # 数据统计
        st.markdown("#### 📈 统计信息")
        stats_df = stock_data.describe()
        st.dataframe(stats_df, width='stretch')
        
        # 绘制K线图
        if 'close' in stock_data.columns:
            st.markdown("#### 📊 价格走势图")
            
            fig = make_subplots(
                rows=2, cols=1,
                shared_xaxes=True,
                vertical_spacing=0.1,
                subplot_titles=('价格走势', '成交量'),
                row_width=[0.2, 0.7]
            )
            
            # 价格走势
            fig.add_trace(
                go.Scatter(
                    x=stock_data.index,
                    y=stock_data['close'],
                    mode='lines',
                    name='收盘价',
                    line=dict(color='blue')
                ),
                row=1, col=1
            )
            
            # 成交量
            if 'volume' in stock_data.columns:
                fig.add_trace(
                    go.Bar(
                        x=stock_data.index,
                        y=stock_data['volume'],
                        name='成交量',
                        marker_color='lightblue'
                    ),
                    row=2, col=1
                )
            
            fig.update_layout(
                title=f"{selected_stock} 价格走势",
                xaxis_title="日期",
                yaxis_title="价格",
                height=600,
                showlegend=True
            )

            st.plotly_chart(fig, width='stretch', key=f"data_price_chart_{selected_stock}")
    
    # 数据下载
    st.markdown("#### 💾 数据下载")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("下载CSV", width='stretch'):
            csv_data = data.to_csv()
            st.download_button(
                label="下载CSV文件",
                data=csv_data,
                file_name=f"stock_data_{info['start_date']}_{info['end_date']}.csv",
                mime="text/csv"
            )
    
    with col2:
        if st.button("下载Excel", width='stretch'):
            excel_data = data.to_excel()
            st.download_button(
                label="下载Excel文件",
                data=excel_data,
                file_name=f"stock_data_{info['start_date']}_{info['end_date']}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
    
    with col3:
        if st.button("下载Parquet", width='stretch'):
            parquet_data = data.to_parquet()
            st.download_button(
                label="下载Parquet文件",
                data=parquet_data,
                file_name=f"stock_data_{info['start_date']}_{info['end_date']}.parquet",
                mime="application/octet-stream"
            )


def show_data_validation(data_manager):
    """显示数据验证"""
    st.markdown("### ✅ 数据验证")
    
    if 'current_data' not in st.session_state:
        st.info("请先在'数据获取'页面获取数据")
        return
    
    data = st.session_state.current_data
    
    # 数据质量验证
    st.markdown("#### 🔍 数据质量检查")
    
    validation_result = data_manager.validate_data(data)
    
    # 显示验证结果
    col1, col2 = st.columns(2)
    
    with col1:
        if validation_result["is_valid"]:
            st.success("✅ 数据质量良好")
        else:
            st.error("❌ 数据存在问题")
        
        st.markdown("**验证指标**")
        st.text(f"完整性: {validation_result['completeness']:.2%}")
        st.text(f"缺失率: {validation_result['missing_rate']:.2%}")
        st.text(f"最大时间间隔: {validation_result['max_gap_days']} 天")
        st.text(f"异常值数量: {validation_result['outlier_count']}")
    
    with col2:
        st.markdown("**数据概览**")
        st.text(f"数据形状: {validation_result['data_shape']}")
        st.text(f"时间范围: {validation_result['date_range']}")
        
        if "error" in validation_result:
            st.error(f"验证错误: {validation_result['error']}")
    
    # 详细分析
    st.markdown("#### 📊 详细分析")
    
    # 缺失值分析
    missing_data = data.isnull().sum()
    if missing_data.sum() > 0:
        st.markdown("**缺失值分析**")
        
        missing_df = pd.DataFrame({
            '字段': missing_data.index,
            '缺失数量': missing_data.values,
            '缺失率': (missing_data.values / len(data) * 100).round(2)
        })
        missing_df = missing_df[missing_df['缺失数量'] > 0]
        
        if not missing_df.empty:
            st.dataframe(missing_df, width='stretch')
            
            # 缺失值分布图
            fig = go.Figure()
            fig.add_trace(go.Bar(
                x=missing_df['字段'],
                y=missing_df['缺失率'],
                name='缺失率 (%)'
            ))
            fig.update_layout(
                title='各字段缺失率分布',
                xaxis_title='字段',
                yaxis_title='缺失率 (%)',
                height=400
            )
            st.plotly_chart(fig, width='stretch', key="data_missing_rate_chart")
        else:
            st.info("没有发现缺失值")
    else:
        st.success("✅ 数据完整，无缺失值")
    
    # 数据分布分析
    st.markdown("**数据分布分析**")
    
    # 选择字段进行分布分析
    numeric_columns = data.select_dtypes(include=[np.number]).columns
    if len(numeric_columns) > 0:
        selected_column = st.selectbox(
            "选择字段进行分布分析",
            options=numeric_columns,
            index=0,
            key="data_validation_column_select"
        )
        
        if selected_column:
            column_data = data[selected_column].dropna()
            
            if len(column_data) > 0:
                # 分布直方图
                fig = go.Figure()
                fig.add_trace(go.Histogram(
                    x=column_data,
                    nbinsx=50,
                    name='分布'
                ))
                fig.update_layout(
                    title=f'{selected_column} 分布直方图',
                    xaxis_title='值',
                    yaxis_title='频次',
                    height=400
                )
                st.plotly_chart(fig, width='stretch', key=f"data_distribution_chart_{selected_column}")
                
                # 统计信息
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    st.metric("均值", f"{column_data.mean():.4f}")
                
                with col2:
                    st.metric("标准差", f"{column_data.std():.4f}")
                
                with col3:
                    st.metric("最小值", f"{column_data.min():.4f}")
                
                with col4:
                    st.metric("最大值", f"{column_data.max():.4f}")
    
    # 时间序列分析
    if isinstance(data.index, pd.DatetimeIndex):
        st.markdown("**时间序列分析**")
        
        # 时间连续性检查
        date_gaps = data.index.to_series().diff().dt.days.dropna()
        large_gaps = date_gaps[date_gaps > 1]
        
        if len(large_gaps) > 0:
            st.warning(f"发现 {len(large_gaps)} 个时间间隔超过1天的缺口")
            
            # 显示最大的几个缺口
            top_gaps = large_gaps.nlargest(5)
            gaps_df = pd.DataFrame({
                '缺口日期': top_gaps.index,
                '间隔天数': top_gaps.values
            })
            st.dataframe(gaps_df, width='stretch')
        else:
            st.success("✅ 时间序列连续")


def show_cache_management(data_manager):
    """显示缓存管理"""
    st.markdown("### 💾 缓存管理")
    
    # 获取缓存信息
    cache_info = data_manager.get_cache_info()
    
    # 缓存概览
    st.markdown("#### 📊 缓存概览")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("缓存大小", f"{cache_info['total_size_mb']:.2f} MB")
    
    with col2:
        st.metric("缓存文件数", cache_info['cache_count'])
    
    with col3:
        st.metric("过期文件数", cache_info['expired_count'])
    
    with col4:
        if cache_info['cache_count'] > 0:
            expire_rate = cache_info['expired_count'] / cache_info['cache_count'] * 100
            st.metric("过期率", f"{expire_rate:.1f}%")
        else:
            st.metric("过期率", "0%")
    
    # 缓存类型分布
    if cache_info.get('type_stats'):
        st.markdown("#### 📈 缓存类型分布")
        
        type_stats = cache_info['type_stats']
        
        # 处理不同的type_stats结构
        if isinstance(type_stats, dict):
            if all(isinstance(v, dict) and 'count' in v for v in type_stats.values()):
                # 新格式：{"data": {"count": 10, "size": 1024}, ...}
                type_names = list(type_stats.keys())
                type_counts = [type_stats[t]['count'] for t in type_names]
            else:
                # 简单格式：{"data": 10, "factor": 5, ...}
                type_names = list(type_stats.keys())
                type_counts = list(type_stats.values())
        else:
            type_names = []
            type_counts = []
        
        if type_names and type_counts and sum(type_counts) > 0:
            fig = go.Figure()
            fig.add_trace(go.Pie(
                labels=type_names,
                values=type_counts,
                name="缓存类型"
            ))
            fig.update_layout(
                title='缓存类型分布',
                height=400
            )
            st.plotly_chart(fig, width='stretch', key="cache_type_distribution_chart")
        else:
            st.info("暂无缓存类型数据")
    
    # 缓存操作
    st.markdown("#### 🔧 缓存操作")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        if st.button("🗑️ 清理过期缓存", width='stretch'):
            if data_manager.clear_cache(expired_only=True):
                st.success("过期缓存清理完成")
                st.rerun()
            else:
                st.error("缓存清理失败")
    
    with col2:
        if st.button("🔧 修复缓存", width='stretch'):
            with st.spinner("正在修复缓存..."):
                repair_stats = data_manager.cache.repair_cache()
                
                if repair_stats["corrupted_files"] > 0:
                    st.success(f"修复完成！删除了 {repair_stats['deleted_files']} 个损坏文件")
                    if repair_stats["errors"]:
                        st.warning(f"修复过程中遇到 {len(repair_stats['errors'])} 个错误")
                        for error in repair_stats["errors"]:
                            st.text(f"• {error}")
                else:
                    st.info("没有发现损坏的缓存文件")
                
                st.rerun()
    
    with col3:
        if st.button("🗑️ 清理所有缓存", width='stretch'):
            if st.button("确认清理", type="secondary"):
                if data_manager.clear_cache():
                    st.success("所有缓存清理完成")
                    st.rerun()
                else:
                    st.error("缓存清理失败")
    
    with col4:
        if st.button("🔄 刷新缓存信息", width='stretch'):
            st.rerun()
    
    # 缓存详情
    st.markdown("#### 📋 缓存详情")
    
    cache_type = st.selectbox(
        "选择缓存类型",
        ["全部", "data", "factor", "result", "temp"],
        index=0,
        key="cache_type_select"
    )
    
    if cache_type == "全部":
        cache_list = data_manager.cache.list_cache()
    else:
        cache_list = data_manager.cache.list_cache(cache_type)
    
    if cache_list:
        # 转换为DataFrame显示
        cache_df = pd.DataFrame(cache_list)
        
        # 格式化显示
        cache_df['created_at'] = pd.to_datetime(cache_df['created_at']).dt.strftime('%Y-%m-%d %H:%M:%S')
        cache_df['file_size'] = (cache_df['file_size'] / 1024).round(2).astype(str) + ' KB'
        cache_df['is_expired'] = cache_df['is_expired'].map({True: '是', False: '否'})
        cache_df['exists'] = cache_df['exists'].map({True: '是', False: '否'})
        
        # 重命名列
        cache_df = cache_df.rename(columns={
            'cache_key': '缓存键',
            'cache_type': '类型',
            'description': '描述',
            'created_at': '创建时间',
            'is_expired': '已过期',
            'exists': '存在',
            'file_size': '文件大小'
        })
        
        st.dataframe(cache_df, width='stretch')
    else:
        st.info("没有找到缓存文件")