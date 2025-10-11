# -*- coding: utf-8 -*-
"""
因子分析页面
"""

import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats

from qlib_factor_platform.data.manager import DataManager
from qlib_factor_platform.config import get_settings

# 注释掉不存在的FactorManager导入，后续如果需要可以添加
# from factors import FactorManager


def show_analysis_page():
    """显示因子分析页面"""
    st.markdown('<h1 class="main-header">📊 因子分析</h1>', unsafe_allow_html=True)
    
    # 初始化数据管理器
    if 'data_manager' not in st.session_state:
        st.session_state.data_manager = DataManager()
    
    data_manager = st.session_state.data_manager
    
    # 检查是否有因子结果
    if 'factor_results' not in st.session_state:
        st.warning("请先在'因子管理'页面计算因子")
        return
    
    # 主要内容区域
    tab1, tab2, tab3 = st.tabs(["📈 IC分析", "📊 分层分析", "🔗 相关性分析"])
    
    with tab1:
        show_ic_analysis(data_manager)
    
    with tab2:
        show_layer_analysis(data_manager)
    
    with tab3:
        show_correlation_analysis(data_manager)


def show_ic_analysis(factor_manager):
    """显示IC分析"""
    st.markdown("### 📈 IC分析")
    
    factor_results = st.session_state.factor_results
    
    if not factor_results:
        st.warning("没有可分析的因子数据")
        return
    
    # 选择因子
    selected_factor = st.selectbox(
        "选择要分析的因子",
        options=list(factor_results.keys()),
        key="ic_analysis_factor_select"
    )

    if selected_factor:
        factor_data = factor_results[selected_factor]

        if factor_data.empty:
            st.error("因子数据为空")
            return

        # IC分析配置
        st.markdown("#### ⚙️ 分析配置")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            forward_period = st.selectbox("预测周期", [1, 5, 10, 20], index=1, key="ic_forward_period")

        with col2:
            ic_method = st.selectbox("IC计算方法", ["Pearson", "Spearman"], index=0, key="ic_method")
        
        with col3:
            rolling_window = st.slider("滚动窗口", min_value=5, max_value=60, value=20)
        
        # 计算IC
        if st.button("🧮 计算IC", type="primary"):
            with st.spinner("正在计算IC..."):
                try:
                    # 获取价格数据用于计算收益率
                    if 'current_data' in st.session_state:
                        price_data = st.session_state.current_data
                        
                        # 计算未来收益率
                        returns_data = calculate_future_returns(price_data, forward_period)
                        
                        if not returns_data.empty:
                            # 计算IC
                            ic_results = calculate_ic(
                                factor_data, 
                                returns_data, 
                                method=ic_method.lower(),
                                rolling_window=rolling_window
                            )
                            
                            if ic_results:
                                st.success("IC计算完成")
                                
                                # 保存结果
                                st.session_state.ic_results = ic_results
                                
                                # 显示IC结果
                                display_ic_results(ic_results, selected_factor)
                            else:
                                st.error("IC计算失败")
                        else:
                            st.error("无法计算收益率数据")
                    else:
                        st.error("请先获取价格数据")
                        
                except Exception as e:
                    st.error(f"IC计算过程中发生错误: {str(e)}")
        
        # 显示已计算的IC结果
        if 'ic_results' in st.session_state:
            ic_results = st.session_state.ic_results
            display_ic_results(ic_results, selected_factor)


def calculate_future_returns(price_data, forward_period):
    """计算未来收益率"""
    try:
        returns_data = pd.DataFrame()
        
        for stock in price_data.columns.get_level_values(0).unique():
            if ('close', stock) in price_data.columns:
                close_prices = price_data[('close', stock)].dropna()
                if len(close_prices) > forward_period:
                    future_returns = close_prices.pct_change(forward_period).shift(-forward_period)
                    returns_data[stock] = future_returns
        
        return returns_data.dropna()
    
    except Exception as e:
        st.error(f"计算未来收益率失败: {str(e)}")
        return pd.DataFrame()


def calculate_ic(factor_data, returns_data, method='pearson', rolling_window=20):
    """计算IC值"""
    try:
        ic_results = {}
        
        # 对齐数据
        common_index = factor_data.index.intersection(returns_data.index)
        if len(common_index) == 0:
            return {}
        
        aligned_factor = factor_data.loc[common_index]
        aligned_returns = returns_data.loc[common_index]
        
        # 计算每个时间点的IC
        ic_series = []
        
        for date in common_index:
            if date in aligned_factor.index and date in aligned_returns.index:
                factor_values = aligned_factor.loc[date].dropna()
                return_values = aligned_returns.loc[date].dropna()
                
                # 找到共同的股票
                common_stocks = factor_values.index.intersection(return_values.index)
                
                if len(common_stocks) >= 10:  # 至少需要10只股票
                    f_vals = factor_values.loc[common_stocks]
                    r_vals = return_values.loc[common_stocks]
                    
                    if method == 'pearson':
                        ic, p_value = stats.pearsonr(f_vals, r_vals)
                    else:  # spearman
                        ic, p_value = stats.spearmanr(f_vals, r_vals)
                    
                    ic_series.append({
                        'date': date,
                        'ic': ic,
                        'p_value': p_value,
                        'count': len(common_stocks)
                    })
        
        if ic_series:
            ic_df = pd.DataFrame(ic_series)
            ic_df.set_index('date', inplace=True)
            
            # 计算滚动IC
            ic_df['ic_rolling'] = ic_df['ic'].rolling(window=rolling_window, min_periods=5).mean()
            
            ic_results = {
                'ic_series': ic_df,
                'ic_mean': ic_df['ic'].mean(),
                'ic_std': ic_df['ic'].std(),
                'ic_ir': ic_df['ic'].mean() / ic_df['ic'].std() if ic_df['ic'].std() > 0 else 0,
                'ic_positive_rate': (ic_df['ic'] > 0).mean(),
                'ic_abs_mean': ic_df['ic'].abs().mean(),
                'total_observations': len(ic_df)
            }
        
        return ic_results
    
    except Exception as e:
        st.error(f"IC计算失败: {str(e)}")
        return {}


def display_ic_results(ic_results, factor_name):
    """显示IC分析结果"""
    if not ic_results:
        return
    
    ic_df = ic_results['ic_series']
    
    # 基本统计
    st.markdown("#### 📊 IC统计摘要")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("IC均值", f"{ic_results['ic_mean']:.4f}")
    
    with col2:
        st.metric("IC标准差", f"{ic_results['ic_std']:.4f}")
    
    with col3:
        st.metric("IC_IR", f"{ic_results['ic_ir']:.4f}")
    
    with col4:
        st.metric("IC胜率", f"{ic_results['ic_positive_rate']:.2%}")
    
    # IC时间序列图
    st.markdown("#### 📈 IC时间序列")
    
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.1,
        subplot_titles=('IC值', '滚动IC均值'),
        row_heights=[0.6, 0.4]
    )
    
    # IC值
    fig.add_trace(
        go.Scatter(
            x=ic_df.index,
            y=ic_df['ic'],
            mode='lines+markers',
            name='IC值',
            line=dict(color='blue')
        ),
        row=1, col=1
    )
    
    # 零线
    fig.add_hline(y=0, line_dash="dash", line_color="red", row=1, col=1)
    
    # 滚动IC
    fig.add_trace(
        go.Scatter(
            x=ic_df.index,
            y=ic_df['ic_rolling'],
            mode='lines',
            name='滚动IC均值',
            line=dict(color='green')
        ),
        row=2, col=1
    )
    
    fig.update_layout(
        title=f'{factor_name} - IC分析',
        height=600,
        showlegend=True
    )

    st.plotly_chart(fig, width='stretch', key=f"ic_analysis_chart_{factor_name}")
    
    # IC分布
    st.markdown("#### 📊 IC分布")
    
    fig2 = go.Figure()
    fig2.add_trace(go.Histogram(
        x=ic_df['ic'],
        nbinsx=30,
        name='IC分布'
    ))
    fig2.add_vline(x=ic_results['ic_mean'], line_dash="dash", line_color="red", 
                   annotation_text=f"均值: {ic_results['ic_mean']:.4f}")
    fig2.update_layout(
        title='IC值分布直方图',
        xaxis_title='IC值',
        yaxis_title='频次',
        height=400
    )
    st.plotly_chart(fig2, width='stretch', key=f"ic_distribution_chart_{factor_name}")
    
    # IC统计表
    st.markdown("#### 📋 详细统计")
    
    stats_data = {
        '指标': ['IC均值', 'IC标准差', 'IC_IR', 'IC胜率', 'IC绝对值均值', '观测数量'],
        '数值': [
            f"{ic_results['ic_mean']:.4f}",
            f"{ic_results['ic_std']:.4f}",
            f"{ic_results['ic_ir']:.4f}",
            f"{ic_results['ic_positive_rate']:.2%}",
            f"{ic_results['ic_abs_mean']:.4f}",
            f"{ic_results['total_observations']}"
        ]
    }
    
    stats_df = pd.DataFrame(stats_data)
    st.dataframe(stats_df, width='stretch')


def show_layer_analysis(factor_manager):
    """显示分层分析"""
    st.markdown("### 📊 分层分析")
    
    factor_results = st.session_state.factor_results
    
    if not factor_results:
        st.warning("没有可分析的因子数据")
        return
    
    # 选择因子
    selected_factor = st.selectbox(
        "选择要分析的因子",
        options=list(factor_results.keys()),
        key="layer_analysis_factor_select"
    )

    if selected_factor:
        factor_data = factor_results[selected_factor]

        if factor_data.empty:
            st.error("因子数据为空")
            return

        # 分层分析配置
        st.markdown("#### ⚙️ 分析配置")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            n_layers = st.selectbox("分层数量", [3, 5, 10], index=1, key="layer_n_layers")

        with col2:
            forward_period = st.selectbox("预测周期", [1, 5, 10, 20], index=1, key="layer_forward_period")

        with col3:
            weight_method = st.selectbox("加权方法", ["等权重", "市值加权"], index=0, key="layer_weight_method")
        
        # 进行分层分析
        if st.button("📊 开始分层分析", type="primary"):
            with st.spinner("正在进行分层分析..."):
                try:
                    # 获取价格数据
                    if 'current_data' in st.session_state:
                        price_data = st.session_state.current_data
                        
                        # 计算分层收益
                        layer_results = calculate_layer_returns(
                            factor_data,
                            price_data,
                            n_layers=n_layers,
                            forward_period=forward_period,
                            weight_method=weight_method
                        )
                        
                        if layer_results:
                            st.success("分层分析完成")
                            
                            # 保存结果
                            st.session_state.layer_results = layer_results
                            
                            # 显示结果
                            display_layer_results(layer_results, selected_factor)
                        else:
                            st.error("分层分析失败")
                    else:
                        st.error("请先获取价格数据")
                        
                except Exception as e:
                    st.error(f"分层分析过程中发生错误: {str(e)}")
        
        # 显示已计算的结果
        if 'layer_results' in st.session_state:
            layer_results = st.session_state.layer_results
            display_layer_results(layer_results, selected_factor)


def calculate_layer_returns(factor_data, price_data, n_layers=5, forward_period=5, weight_method="等权重"):
    """计算分层收益"""
    try:
        layer_returns = {}
        
        # 对齐数据
        common_index = factor_data.index.intersection(price_data.index)
        if len(common_index) == 0:
            return {}
        
        for date in common_index:
            if date in factor_data.index:
                # 获取当日的因子值
                factor_values = factor_data.loc[date].dropna()
                
                if len(factor_values) >= n_layers * 2:  # 确保有足够的股票进行分层
                    # 计算分位数
                    quantiles = np.linspace(0, 1, n_layers + 1)
                    layers = {}
                    
                    for i in range(n_layers):
                        lower_bound = quantiles[i]
                        upper_bound = quantiles[i + 1]
                        
                        if i == n_layers - 1:
                            layer_stocks = factor_values[
                                (factor_values >= lower_bound) & 
                                (factor_values <= upper_bound)
                            ].index
                        else:
                            layer_stocks = factor_values[
                                (factor_values >= lower_bound) & 
                                (factor_values < upper_bound)
                            ].index
                        
                        layers[f'Layer_{i+1}'] = layer_stocks
                    
                    # 计算各层收益
                    layer_daily_returns = {}
                    
                    for layer_name, stocks in layers.items():
                        if len(stocks) > 0:
                            returns = []
                            
                            for stock in stocks:
                                if ('close', stock) in price_data.columns:
                                    close_prices = price_data[('close', stock)]
                                    if date in close_prices.index:
                                        current_price = close_prices.loc[date]
                                        
                                        # 找到forward_period天后的价格
                                        future_dates = close_prices.index[close_prices.index > date]
                                        if len(future_dates) >= forward_period:
                                            future_price = close_prices.loc[future_dates[forward_period - 1]]
                                            stock_return = (future_price - current_price) / current_price
                                            returns.append(stock_return)
                            
                            if returns:
                                layer_daily_returns[layer_name] = np.mean(returns)
                    
                    if layer_daily_returns:
                        layer_returns[date] = layer_daily_returns
        
        if layer_returns:
            layer_df = pd.DataFrame.from_dict(layer_returns, orient='index')
            
            # 计算累计收益
            layer_cumulative = (1 + layer_df).cumprod()
            
            # 计算统计指标
            layer_stats = {}
            for column in layer_df.columns:
                returns = layer_df[column].dropna()
                if len(returns) > 0:
                    layer_stats[column] = {
                        'total_return': layer_cumulative[column].iloc[-1] - 1,
                        'annual_return': (layer_cumulative[column].iloc[-1] ** (252 / len(layer_cumulative)) - 1),
                        'volatility': returns.std() * np.sqrt(252),
                        'sharpe_ratio': (returns.mean() / returns.std() * np.sqrt(252)) if returns.std() > 0 else 0,
                        'max_drawdown': calculate_max_drawdown(layer_cumulative[column])
                    }
            
            return {
                'layer_returns': layer_df,
                'layer_cumulative': layer_cumulative,
                'layer_stats': layer_stats
            }
    
    except Exception as e:
        st.error(f"分层收益计算失败: {str(e)}")
        return {}


def calculate_max_drawdown(cumulative_returns):
    """计算最大回撤"""
    peak = cumulative_returns.expanding().max()
    drawdown = (cumulative_returns - peak) / peak
    return drawdown.min()


def display_layer_results(layer_results, factor_name):
    """显示分层分析结果"""
    if not layer_results:
        return
    
    layer_cumulative = layer_results['layer_cumulative']
    layer_stats = layer_results['layer_stats']
    
    # 分层收益曲线
    st.markdown("#### 📈 分层收益曲线")
    
    fig = go.Figure()
    
    colors = ['red', 'orange', 'yellow', 'lightgreen', 'green', 'blue', 'purple']
    
    for i, column in enumerate(layer_cumulative.columns):
        fig.add_trace(go.Scatter(
            x=layer_cumulative.index,
            y=layer_cumulative[column],
            mode='lines',
            name=column,
            line=dict(color=colors[i % len(colors)])
        ))
    
    fig.update_layout(
        title=f'{factor_name} - 分层收益曲线',
        xaxis_title='日期',
        yaxis_title='累计收益',
        height=500,
        showlegend=True
    )

    st.plotly_chart(fig, width='stretch', key=f"layer_returns_chart_{factor_name}")
    
    # 分层统计
    st.markdown("#### 📊 分层统计")
    
    stats_data = []
    for layer_name, stats in layer_stats.items():
        stats_data.append({
            '分层': layer_name,
            '总收益率': f"{stats['total_return']:.2%}",
            '年化收益率': f"{stats['annual_return']:.2%}",
            '年化波动率': f"{stats['volatility']:.2%}",
            '夏普比率': f"{stats['sharpe_ratio']:.4f}",
            '最大回撤': f"{stats['max_drawdown']:.2%}"
        })
    
    stats_df = pd.DataFrame(stats_data)
    st.dataframe(stats_df, width='stretch')
    
    # 收益分布
    st.markdown("#### 📊 收益分布")
    
    fig2 = go.Figure()
    
    layer_names = list(layer_stats.keys())
    total_returns = [layer_stats[name]['total_return'] for name in layer_names]
    
    fig2.add_trace(go.Bar(
        x=layer_names,
        y=total_returns,
        name='总收益率',
        marker_color=['red' if r < 0 else 'green' for r in total_returns]
    ))
    
    fig2.update_layout(
        title='各层总收益率对比',
        xaxis_title='分层',
        yaxis_title='总收益率',
        height=400
    )

    st.plotly_chart(fig2, width='stretch', key=f"layer_returns_bar_chart_{factor_name}")


def show_correlation_analysis(factor_manager):
    """显示相关性分析"""
    st.markdown("### 🔗 相关性分析")
    
    factor_results = st.session_state.factor_results
    
    if not factor_results:
        st.warning("没有可分析的因子数据")
        return
    
    # 选择要分析的因子
    selected_factors = st.multiselect(
        "选择要分析的因子（最多10个）",
        options=list(factor_results.keys()),
        default=list(factor_results.keys())[:5]
    )
    
    if len(selected_factors) < 2:
        st.warning("请至少选择2个因子进行相关性分析")
        return
    
    if len(selected_factors) > 10:
        st.warning("最多选择10个因子")
        return
    
    # 计算相关性矩阵
    if st.button("🔗 计算相关性", type="primary"):
        with st.spinner("正在计算相关性..."):
            try:
                correlation_matrix = calculate_factor_correlation(
                    factor_results, 
                    selected_factors
                )
                
                if correlation_matrix is not None:
                    st.success("相关性计算完成")
                    
                    # 显示相关性矩阵
                    display_correlation_matrix(correlation_matrix)
                else:
                    st.error("相关性计算失败")
                    
            except Exception as e:
                st.error(f"相关性计算过程中发生错误: {str(e)}")


def calculate_factor_correlation(factor_results, selected_factors):
    """计算因子相关性矩阵"""
    try:
        # 对齐并合并因子数据
        aligned_factors = {}
        
        for factor_name in selected_factors:
            factor_data = factor_results[factor_name]
            if not factor_data.empty:
                # 展平数据
                factor_flat = factor_data.stack().dropna()
                aligned_factors[factor_name] = factor_flat
        
        if len(aligned_factors) < 2:
            return None
        
        # 创建DataFrame
        correlation_df = pd.DataFrame(aligned_factors)
        
        # 计算相关性矩阵
        corr_matrix = correlation_df.corr()
        
        return corr_matrix
    
    except Exception as e:
        st.error(f"因子相关性计算失败: {str(e)}")
        return None


def display_correlation_matrix(corr_matrix):
    """显示相关性矩阵"""
    # 相关性热力图
    st.markdown("#### 📊 因子相关性热力图")
    
    fig = go.Figure(data=go.Heatmap(
        z=corr_matrix.values,
        x=corr_matrix.columns,
        y=corr_matrix.columns,
        colorscale='RdBu',
        zmid=0,
        text=corr_matrix.round(3).values,
        texttemplate="%{text}",
        textfont={"size": 10},
        hoverongaps=False
    ))
    
    fig.update_layout(
        title='因子相关性矩阵',
        width=600,
        height=600
    )
    
    st.plotly_chart(fig, width='stretch', key="correlation_heatmap_chart")
    
    # 相关性统计表
    st.markdown("#### 📋 相关性统计")
    
    # 找出高相关性的因子对
    high_corr_pairs = []
    
    for i in range(len(corr_matrix.columns)):
        for j in range(i + 1, len(corr_matrix.columns)):
            corr_value = corr_matrix.iloc[i, j]
            if abs(corr_value) > 0.7:  # 高相关性阈值
                high_corr_pairs.append({
                    '因子对': f"{corr_matrix.columns[i]} - {corr_matrix.columns[j]}",
                    '相关系数': f"{corr_value:.4f}",
                    '相关性强度': '强正相关' if corr_value > 0.7 else '强负相关'
                })
    
    if high_corr_pairs:
        st.warning(f"发现 {len(high_corr_pairs)} 对高相关性因子（|r| > 0.7）:")
        high_corr_df = pd.DataFrame(high_corr_pairs)
        st.dataframe(high_corr_df, width='stretch')
    else:
        st.success("没有发现高相关性因子对（|r| > 0.7）")
    
    # 相关性分布
    st.markdown("#### 📈 相关系数分布")
    
    # 提取上三角矩阵的相关系数
    corr_values = []
    for i in range(len(corr_matrix.columns)):
        for j in range(i + 1, len(corr_matrix.columns)):
            corr_values.append(corr_matrix.iloc[i, j])
    
    if corr_values:
        fig2 = go.Figure()
        fig2.add_trace(go.Histogram(
            x=corr_values,
            nbinsx=20,
            name='相关系数分布'
        ))
        fig2.update_layout(
            title='因子相关系数分布',
            xaxis_title='相关系数',
            yaxis_title='频次',
            height=400
        )
        st.plotly_chart(fig2, width='stretch', key="correlation_distribution_chart")
        
        # 统计信息
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("平均相关系数", f"{np.mean(corr_values):.4f}")
        
        with col2:
            st.metric("相关系数标准差", f"{np.std(corr_values):.4f}")
        
        with col3:
            high_corr_rate = sum(1 for x in corr_values if abs(x) > 0.7) / len(corr_values)
            st.metric("高相关性比例", f"{high_corr_rate:.2%}")