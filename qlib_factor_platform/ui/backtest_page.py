# -*- coding: utf-8 -*-
"""
策略回测页面
"""

import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from qlib_factor_platform.factors import FactorManager
from qlib_factor_platform.data import DataManager
from qlib_factor_platform.config import get_settings


def show_backtest_page():
    """显示策略回测页面"""
    st.markdown('<h1 class="main-header">🎯 策略回测</h1>', unsafe_allow_html=True)
    
    # 初始化因子管理器
    if 'factor_manager' not in st.session_state:
        st.session_state.factor_manager = FactorManager()
    
    factor_manager = st.session_state.factor_manager
    
    # 检查是否有因子结果
    if 'factor_results' not in st.session_state:
        st.warning("请先在'因子管理'页面计算因子")
        return
    
    # 主要内容区域
    tab1, tab2, tab3 = st.tabs(["⚙️ 策略配置", "📊 回测执行", "📈 绩效分析"])
    
    with tab1:
        show_strategy_configuration(factor_manager)
    
    with tab2:
        show_backtest_execution(factor_manager)
    
    with tab3:
        show_performance_analysis()


def show_strategy_configuration(factor_manager):
    """显示策略配置"""
    st.markdown("### ⚙️ 策略配置")
    
    factor_results = st.session_state.factor_results
    
    # 因子选择
    st.markdown("#### 🧮 因子选择")
    
    selected_factor = st.selectbox(
        "选择选股因子",
        options=list(factor_results.keys())
    )
    
    if selected_factor:
        factor_info = factor_manager._get_factor_info(selected_factor)
        if factor_info:
            col1, col2 = st.columns(2)
            
            with col1:
                st.text(f"因子名称: {factor_info.get('name', selected_factor)}")
                st.text(f"因子类别: {factor_info.get('category', '未分类')}")
            
            with col2:
                st.text(f"因子方向: {factor_info.get('direction', '正向')}")
                st.text(f"因子类型: {factor_info.get('type', 'preset')}")
    
    # 策略参数
    st.markdown("#### 📊 策略参数")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        topk = st.slider("选股数量", min_value=5, max_value=100, value=30, step=5)
        factor_direction = st.selectbox("因子方向", ["正向", "负向"], index=0, key="backtest_factor_direction")

    with col2:
        rebalance_freq = st.selectbox("调仓频率", ["每日", "每周", "每月"], index=1, key="backtest_rebalance_freq")
        weight_method = st.selectbox("加权方式", ["等权重", "市值加权"], index=0, key="backtest_weight_method")

    with col3:
        benchmark = st.selectbox("基准指数", ["000300.SH", "000905.SH", "000852.SH"], index=0, key="backtest_benchmark")
    
    # 交易成本
    st.markdown("#### 💰 交易成本")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        open_cost = st.number_input("开仓成本(%)", min_value=0.0, max_value=1.0, value=0.05, step=0.01) / 100
        close_cost = st.number_input("平仓成本(%)", min_value=0.0, max_value=1.0, value=0.15, step=0.01) / 100
    
    with col2:
        min_cost = st.number_input("最小交易成本", min_value=0.0, max_value=50.0, value=5.0, step=1.0)
    
    with col3:
        slippage = st.number_input("滑点(%)", min_value=0.0, max_value=1.0, value=0.1, step=0.01) / 100
    
    # 回测时间范围
    st.markdown("#### 📅 回测时间范围")
    
    if 'current_data' in st.session_state:
        data_info = st.session_state.data_info
        
        col1, col2 = st.columns(2)
        
        with col1:
            backtest_start = st.date_input(
                "回测开始日期",
                value=pd.to_datetime(data_info['start_date']).date()
            )
        
        with col2:
            backtest_end = st.date_input(
                "回测结束日期",
                value=pd.to_datetime(data_info['end_date']).date()
            )
    
    # 保存策略配置
    strategy_config = {
        'factor_name': selected_factor,
        'topk': topk,
        'factor_direction': factor_direction,
        'rebalance_freq': rebalance_freq,
        'weight_method': weight_method,
        'benchmark': benchmark,
        'open_cost': open_cost,
        'close_cost': close_cost,
        'min_cost': min_cost,
        'slippage': slippage,
        'backtest_start': backtest_start,
        'backtest_end': backtest_end
    }
    
    # 保存到会话状态
    st.session_state.strategy_config = strategy_config
    
    # 显示配置摘要
    st.markdown("#### 📋 策略配置摘要")
    
    config_summary = f"""
    **选股因子**: {selected_factor} ({factor_direction})
    **选股数量**: {topk}
    **调仓频率**: {rebalance_freq}
    **加权方式**: {weight_method}
    **基准指数**: {benchmark}
    **交易成本**: 开仓{open_cost:.2%} / 平仓{close_cost:.2%}
    **回测期间**: {backtest_start} 至 {backtest_end}
    """
    
    st.markdown(config_summary)
    
    # 验证配置
    if st.button("✅ 验证配置", type="primary"):
        validate_strategy_config(strategy_config)


def validate_strategy_config(config):
    """验证策略配置"""
    try:
        # 基本验证
        if not config.get('factor_name'):
            st.error("请选择选股因子")
            return False
        
        if config.get('topk', 0) <= 0:
            st.error("选股数量必须大于0")
            return False
        
        if config.get('backtest_start') >= config.get('backtest_end'):
            st.error("回测开始日期必须早于结束日期")
            return False
        
        # 检查数据覆盖
        if 'current_data' in st.session_state:
            data_info = st.session_state.data_info
            data_start = pd.to_datetime(data_info['start_date']).date()
            data_end = pd.to_datetime(data_info['end_date']).date()
            
            if config['backtest_start'] < data_start or config['backtest_end'] > data_end:
                st.warning("回测时间范围超出数据范围，将自动调整")
                config['backtest_start'] = max(config['backtest_start'], data_start)
                config['backtest_end'] = min(config['backtest_end'], data_end)
        
        st.success("✅ 策略配置验证通过")
        return True
        
    except Exception as e:
        st.error(f"配置验证失败: {str(e)}")
        return False


def show_backtest_execution(factor_manager):
    """显示回测执行"""
    st.markdown("### 📊 回测执行")
    
    if 'strategy_config' not in st.session_state:
        st.warning("请先在'策略配置'页面配置策略")
        return
    
    strategy_config = st.session_state.strategy_config
    
    # 显示当前配置
    st.markdown("#### 📋 当前策略配置")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.text(f"选股因子: {strategy_config['factor_name']}")
        st.text(f"选股数量: {strategy_config['topk']}")
        st.text(f"调仓频率: {strategy_config['rebalance_freq']}")
        st.text(f"加权方式: {strategy_config['weight_method']}")
    
    with col2:
        st.text(f"基准指数: {strategy_config['benchmark']}")
        st.text(f"回测期间: {strategy_config['backtest_start']} 至 {strategy_config['backtest_end']}")
        st.text(f"开仓成本: {strategy_config['open_cost']:.2%}")
        st.text(f"平仓成本: {strategy_config['close_cost']:.2%}")
    
    # 执行回测
    if st.button("🚀 开始回测", type="primary"):
        with st.spinner("正在执行回测..."):
            try:
                # 执行回测
                backtest_results = execute_backtest(strategy_config, factor_manager)
                
                if backtest_results:
                    st.success("回测执行完成")
                    
                    # 保存结果
                    st.session_state.backtest_results = backtest_results
                    
                    # 显示基本结果
                    display_basic_backtest_results(backtest_results)
                else:
                    st.error("回测执行失败")
                    
            except Exception as e:
                st.error(f"回测执行过程中发生错误: {str(e)}")
    
    # 显示已执行的回测结果
    if 'backtest_results' in st.session_state:
        backtest_results = st.session_state.backtest_results
        display_basic_backtest_results(backtest_results)


def execute_backtest(strategy_config, factor_manager):
    """执行回测"""
    try:
        # 获取因子数据
        factor_results = st.session_state.factor_results
        factor_name = strategy_config['factor_name']
        
        if factor_name not in factor_results:
            st.error(f"因子 {factor_name} 数据不存在")
            return None
        
        factor_data = factor_results[factor_name]
        
        # 获取价格数据
        if 'current_data' not in st.session_state:
            st.error("价格数据不存在")
            return None
        
        price_data = st.session_state.current_data
        
        # 确定回测时间范围
        backtest_start = pd.to_datetime(strategy_config['backtest_start'])
        backtest_end = pd.to_datetime(strategy_config['backtest_end'])
        
        # 对齐数据
        common_dates = factor_data.index.intersection(
            pd.date_range(start=backtest_start, end=backtest_end, freq='D')
        )
        
        if len(common_dates) == 0:
            st.error("没有可用的回测日期")
            return None
        
        # 执行简单的回测逻辑
        backtest_results = simple_backtest(
            factor_data,
            price_data,
            strategy_config,
            common_dates
        )
        
        return backtest_results
        
    except Exception as e:
        st.error(f"回测执行失败: {str(e)}")
        return None


def simple_backtest(factor_data, price_data, strategy_config, common_dates):
    """简单回测实现"""
    try:
        # 初始化结果
        portfolio_value = []
        benchmark_value = []
        positions = []
        dates = []
        
        initial_value = 1000000  # 初始资金100万
        current_value = initial_value
        benchmark_initial = initial_value
        
        topk = strategy_config['topk']
        factor_direction = strategy_config['factor_direction']
        open_cost = strategy_config['open_cost']
        close_cost = strategy_config['close_cost']
        
        # 调仓频率映射
        freq_map = {"每日": "D", "每周": "W", "每月": "M"}
        rebalance_freq = freq_map.get(strategy_config['rebalance_freq'], "W")
        
        # 生成调仓日期
        rebalance_dates = pd.date_range(
            start=common_dates[0],
            end=common_dates[-1],
            freq=rebalance_freq
        )
        
        for date in common_dates:
            if date not in factor_data.index:
                continue
            
            dates.append(date)
            
            # 检查是否需要调仓
            if date in rebalance_dates or len(portfolio_value) == 0:
                # 选股
                factor_values = factor_data.loc[date].dropna()
                
                if len(factor_values) >= topk:
                    # 根据因子方向排序
                    if factor_direction == "正向":
                        selected_stocks = factor_values.nlargest(topk).index
                    else:
                        selected_stocks = factor_values.nsmallest(topk).index
                    
                    # 计算权重
                    if strategy_config['weight_method'] == "等权重":
                        weights = [1.0 / topk] * topk
                    else:
                        # 简单的市值加权（这里用等权重代替）
                        weights = [1.0 / topk] * topk
                    
                    positions.append(dict(zip(selected_stocks, weights)))
                else:
                    positions.append({})
            else:
                positions.append(positions[-1] if positions else {})
            
            # 计算组合收益
            daily_return = 0
            current_positions = positions[-1]
            
            for stock, weight in current_positions.items():
                if ('close', stock) in price_data.columns:
                    stock_prices = price_data[('close', stock)]
                    
                    if date in stock_prices.index:
                        # 计算股票收益率（简化处理）
                        prev_date = stock_prices.index[stock_prices.index < date].max()
                        if pd.notna(prev_date) and prev_date in stock_prices.index:
                            stock_return = (stock_prices.loc[date] - stock_prices.loc[prev_date]) / stock_prices.loc[prev_date]
                            daily_return += weight * stock_return
            
            # 应用交易成本（简化）
            if len(positions) > 1 and positions[-1] != positions[-2]:
                daily_return -= (open_cost + close_cost) * 0.1  # 简化的交易成本
            
            current_value *= (1 + daily_return)
            portfolio_value.append(current_value)
            
            # 基准收益（简化处理）
            benchmark_return = 0.0001  # 简化的基准日收益率
            benchmark_initial *= (1 + benchmark_return)
            benchmark_value.append(benchmark_initial)
        
        if portfolio_value:
            results = {
                'dates': dates,
                'portfolio_value': portfolio_value,
                'benchmark_value': benchmark_value,
                'positions': positions,
                'strategy_config': strategy_config
            }
            
            # 计算绩效指标
            results['performance'] = calculate_performance_metrics(results)
            
            return results
        
        return None
        
    except Exception as e:
        st.error(f"回测计算失败: {str(e)}")
        return None


def calculate_performance_metrics(results):
    """计算绩效指标"""
    try:
        portfolio_values = np.array(results['portfolio_value'])
        benchmark_values = np.array(results['benchmark_value'])
        
        # 计算收益率
        portfolio_returns = np.diff(portfolio_values) / portfolio_values[:-1]
        benchmark_returns = np.diff(benchmark_values) / benchmark_values[:-1]
        
        # 总收益率
        total_return = (portfolio_values[-1] / portfolio_values[0]) - 1
        benchmark_total_return = (benchmark_values[-1] / benchmark_values[0]) - 1
        
        # 年化收益率
        n_days = len(portfolio_values)
        annual_return = (portfolio_values[-1] / portfolio_values[0]) ** (252 / n_days) - 1
        benchmark_annual_return = (benchmark_values[-1] / benchmark_values[0]) ** (252 / n_days) - 1
        
        # 波动率
        volatility = np.std(portfolio_returns) * np.sqrt(252)
        benchmark_volatility = np.std(benchmark_returns) * np.sqrt(252)
        
        # 夏普比率
        sharpe_ratio = annual_return / volatility if volatility > 0 else 0
        benchmark_sharpe_ratio = benchmark_annual_return / benchmark_volatility if benchmark_volatility > 0 else 0
        
        # 最大回撤
        max_drawdown = calculate_max_drawdown_series(portfolio_values)
        benchmark_max_drawdown = calculate_max_drawdown_series(benchmark_values)
        
        # 超额收益
        excess_returns = portfolio_returns - benchmark_returns
        excess_return = total_return - benchmark_total_return
        tracking_error = np.std(excess_returns) * np.sqrt(252)
        information_ratio = excess_return / tracking_error if tracking_error > 0 else 0
        
        # 胜率
        win_rate = np.mean(excess_returns > 0)
        
        return {
            'total_return': total_return,
            'benchmark_total_return': benchmark_total_return,
            'excess_return': excess_return,
            'annual_return': annual_return,
            'benchmark_annual_return': benchmark_annual_return,
            'volatility': volatility,
            'benchmark_volatility': benchmark_volatility,
            'sharpe_ratio': sharpe_ratio,
            'benchmark_sharpe_ratio': benchmark_sharpe_ratio,
            'max_drawdown': max_drawdown,
            'benchmark_max_drawdown': benchmark_max_drawdown,
            'information_ratio': information_ratio,
            'tracking_error': tracking_error,
            'win_rate': win_rate
        }
        
    except Exception as e:
        st.error(f"绩效指标计算失败: {str(e)}")
        return {}


def calculate_max_drawdown_series(values):
    """计算最大回撤"""
    peak = np.maximum.accumulate(values)
    drawdown = (values - peak) / peak
    return np.min(drawdown)


def display_basic_backtest_results(backtest_results):
    """显示基本回测结果"""
    if not backtest_results or 'performance' not in backtest_results:
        return
    
    performance = backtest_results['performance']
    
    # 绩效指标
    st.markdown("#### 📊 绩效指标")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("总收益率", f"{performance['total_return']:.2%}")
    
    with col2:
        st.metric("年化收益率", f"{performance['annual_return']:.2%}")
    
    with col3:
        st.metric("夏普比率", f"{performance['sharpe_ratio']:.4f}")
    
    with col4:
        st.metric("最大回撤", f"{performance['max_drawdown']:.2%}")
    
    # 与基准对比
    st.markdown("#### 📈 与基准对比")
    
    comparison_data = {
        '指标': ['总收益率', '年化收益率', '年化波动率', '夏普比率', '最大回撤'],
        '策略': [
            f"{performance['total_return']:.2%}",
            f"{performance['annual_return']:.2%}",
            f"{performance['volatility']:.2%}",
            f"{performance['sharpe_ratio']:.4f}",
            f"{performance['max_drawdown']:.2%}"
        ],
        '基准': [
            f"{performance['benchmark_total_return']:.2%}",
            f"{performance['benchmark_annual_return']:.2%}",
            f"{performance['benchmark_volatility']:.2%}",
            f"{performance['benchmark_sharpe_ratio']:.4f}",
            f"{performance['benchmark_max_drawdown']:.2%}"
        ]
    }
    
    comparison_df = pd.DataFrame(comparison_data)
    st.dataframe(comparison_df, width='stretch')
    
    # 超额收益指标
    st.markdown("#### 🎯 超额收益指标")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("超额收益", f"{performance['excess_return']:.2%}")
    
    with col2:
        st.metric("信息比率", f"{performance['information_ratio']:.4f}")
    
    with col3:
        st.metric("跟踪误差", f"{performance['tracking_error']:.2%}")
    
    with col4:
        st.metric("胜率", f"{performance['win_rate']:.2%}")
    
    # 净值曲线
    st.markdown("#### 📈 净值曲线")
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=backtest_results['dates'],
        y=backtest_results['portfolio_value'],
        mode='lines',
        name='策略净值',
        line=dict(color='blue')
    ))
    
    fig.add_trace(go.Scatter(
        x=backtest_results['dates'],
        y=backtest_results['benchmark_value'],
        mode='lines',
        name='基准净值',
        line=dict(color='red', dash='dash')
    ))
    
    fig.update_layout(
        title='策略净值 vs 基准',
        xaxis_title='日期',
        yaxis_title='净值',
        height=500,
        showlegend=True
    )
    
    st.plotly_chart(fig, width='stretch', key="backtest_performance_chart")


def show_performance_analysis():
    """显示绩效分析"""
    st.markdown("### 📈 绩效分析")
    
    if 'backtest_results' not in st.session_state:
        st.warning("请先在'回测执行'页面运行回测")
        return
    
    backtest_results = st.session_state.backtest_results
    performance = backtest_results.get('performance', {})
    
    if not performance:
        st.error("没有绩效数据")
        return
    
    # 详细绩效分析
    st.markdown("#### 📊 详细绩效分析")
    
    # 风险收益散点图
    col1, col2 = st.columns(2)
    
    with col1:
        fig1 = go.Figure()
        
        fig1.add_trace(go.Scatter(
            x=[performance['volatility']],
            y=[performance['annual_return']],
            mode='markers+text',
            name='策略',
            text=['策略'],
            textposition="top center",
            marker=dict(size=12, color='blue')
        ))
        
        fig1.add_trace(go.Scatter(
            x=[performance['benchmark_volatility']],
            y=[performance['benchmark_annual_return']],
            mode='markers+text',
            name='基准',
            text=['基准'],
            textposition="top center",
            marker=dict(size=12, color='red')
        ))
        
        fig1.update_layout(
            title='风险收益散点图',
            xaxis_title='年化波动率',
            yaxis_title='年化收益率',
            height=400
        )
        
        st.plotly_chart(fig1, width='stretch', key="backtest_risk_return_chart")
    
    with col2:
        # 回撤分析
        portfolio_values = np.array(backtest_results['portfolio_value'])
        
        # 计算回撤序列
        peak = np.maximum.accumulate(portfolio_values)
        drawdown = (portfolio_values - peak) / peak
        
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(
            x=backtest_results['dates'],
            y=drawdown,
            mode='lines',
            name='回撤',
            fill='tonexty',
            line=dict(color='red')
        ))
        
        fig2.update_layout(
            title='策略回撤分析',
            xaxis_title='日期',
            yaxis_title='回撤',
            height=400
        )
        
        st.plotly_chart(fig2, width='stretch', key="backtest_drawdown_chart")
    
    # 月度收益热力图
    st.markdown("#### 📊 月度收益分析")
    
    try:
        monthly_returns = calculate_monthly_returns(backtest_results)
        if monthly_returns is not None:
            fig3 = go.Figure(data=go.Heatmap(
                z=monthly_returns.values,
                x=monthly_returns.columns,
                y=monthly_returns.index,
                colorscale='RdBu',
                zmid=0,
                text=monthly_returns.round(3).values,
                texttemplate="%{text:.1%}",
                textfont={"size": 10}
            ))
            
            fig3.update_layout(
                title='月度收益热力图',
                height=400
            )
            
            st.plotly_chart(fig3, width='stretch', key="backtest_monthly_heatmap_chart")
    
    except Exception as e:
        st.error(f"月度收益分析失败: {str(e)}")
    
    # 持仓分析
    st.markdown("#### 📋 持仓分析")
    
    positions = backtest_results.get('positions', [])
    if positions:
        # 计算持仓统计
        position_counts = [len(pos) for pos in positions]
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("平均持仓数量", f"{np.mean(position_counts):.1f}")
        
        with col2:
            st.metric("最大持仓数量", f"{np.max(position_counts)}")
        
        with col3:
            st.metric("最小持仓数量", f"{np.min(position_counts)}")
        
        # 持仓数量变化
        fig4 = go.Figure()
        fig4.add_trace(go.Scatter(
            x=backtest_results['dates'][:len(position_counts)],
            y=position_counts,
            mode='lines',
            name='持仓数量',
            line=dict(color='blue')
        ))
        
        fig4.update_layout(
            title='持仓数量变化',
            xaxis_title='日期',
            yaxis_title='持仓数量',
            height=400
        )
        
        st.plotly_chart(fig4, width='stretch', key="backtest_position_chart")


def calculate_monthly_returns(backtest_results):
    """计算月度收益"""
    try:
        portfolio_values = np.array(backtest_results['portfolio_value'])
        dates = backtest_results['dates']
        
        # 创建DataFrame
        returns_df = pd.DataFrame({
            'date': dates,
            'value': portfolio_values
        })
        
        returns_df.set_index('date', inplace=True)
        
        # 计算日收益率
        returns_df['return'] = returns_df['value'].pct_change()
        
        # 按月分组
        monthly_returns = returns_df['return'].resample('M').apply(lambda x: (1 + x).prod() - 1)
        
        # 创建透视表
        monthly_returns.index = pd.to_datetime(monthly_returns.index)
        monthly_returns_pivot = monthly_returns.groupby([monthly_returns.index.year, monthly_returns.index.month]).first().unstack()
        
        # 重命名列
        month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 
                       'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        monthly_returns_pivot.columns = [month_names[i-1] for i in monthly_returns_pivot.columns]
        
        return monthly_returns_pivot
        
    except Exception as e:
        st.error(f"月度收益计算失败: {str(e)}")
        return None