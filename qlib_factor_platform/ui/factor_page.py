# -*- coding: utf-8 -*-
"""
因子管理页面
"""

import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from qlib_factor_platform.factors.manager import FactorManager
from qlib_factor_platform.data.manager import DataManager
from qlib_factor_platform.config import get_settings


def show_factor_page():
    """显示因子管理页面"""
    st.markdown('<h1 class="main-header">🧮 因子管理</h1>', unsafe_allow_html=True)
    
    # 初始化因子管理器
    if 'factor_manager' not in st.session_state:
        st.session_state.factor_manager = FactorManager()
    
    factor_manager = st.session_state.factor_manager
    
    # 侧边栏配置
    with st.sidebar:
        st.markdown("### 🔧 因子配置")
        
        # 因子类别选择
        categories = factor_manager.get_factor_categories()
        selected_category = st.selectbox(
            "选择因子类别",
            ["全部"] + categories,
            index=0,
            key="factor_category_select"
        )
        
        # 因子搜索
        search_keyword = st.text_input("搜索因子", placeholder="输入关键词搜索...")
        
        # 显示选项
        show_preset = st.checkbox("显示预置因子", value=True)
        show_custom = st.checkbox("显示自定义因子", value=True)
    
    # 主要内容区域
    tab1, tab2, tab3, tab4 = st.tabs(["📋 因子库", "✏️ 自定义因子", "🧮 因子计算", "📊 因子分析"])
    
    with tab1:
        show_factor_library(factor_manager, selected_category, search_keyword, show_preset, show_custom)
    
    with tab2:
        show_custom_factor_editor(factor_manager)
    
    with tab3:
        show_factor_calculation(factor_manager)
    
    with tab4:
        show_factor_analysis(factor_manager)


def show_factor_library(factor_manager, selected_category, search_keyword, show_preset, show_custom):
    """显示因子库"""
    st.markdown("### 📋 因子库")
    
    # 获取因子列表
    if selected_category == "全部":
        factors = factor_manager.get_available_factors()
    else:
        factors = factor_manager.get_available_factors(selected_category)
    
    # 搜索过滤
    if search_keyword:
        factors = factor_manager.search_factors(search_keyword)
    
    # 类型过滤
    if not show_preset:
        factors = {k: v for k, v in factors.items() if v.get("type") != "preset"}
    if not show_custom:
        factors = {k: v for k, v in factors.items() if v.get("type") != "custom"}
    
    # 显示统计信息
    st.markdown(f"**找到 {len(factors)} 个因子**")
    
    if factors:
        # 转换为DataFrame
        factor_list = []
        for name, info in factors.items():
            factor_list.append({
                "因子名称": name,
                "显示名称": info.get("name", name),
                "类别": info.get("category", "未分类"),
                "描述": info.get("description", ""),
                "方向": info.get("direction", "正向"),
                "类型": info.get("type", "preset")
            })
        
        factor_df = pd.DataFrame(factor_list)
        
        # 显示因子表格
        st.dataframe(factor_df, width='stretch')
        
        # 因子详情
        st.markdown("### 🔍 因子详情")
        
        selected_factor = st.selectbox(
            "选择因子查看详情",
            options=list(factors.keys()),
            index=0,
            key="factor_detail_select"
        )
        
        if selected_factor:
            factor_info = factors[selected_factor]
            
            col1, col2 = st.columns([1, 2])
            
            with col1:
                st.markdown("**基本信息**")
                st.text(f"名称: {factor_info.get('name', selected_factor)}")
                st.text(f"类别: {factor_info.get('category', '未分类')}")
                st.text(f"方向: {factor_info.get('direction', '正向')}")
                st.text(f"类型: {factor_info.get('type', 'preset')}")
            
            with col2:
                st.markdown("**因子表达式**")
                st.code(factor_info.get("expression", ""), language="python")
                
                st.markdown("**描述**")
                st.text(factor_info.get("description", ""))
            
            # 验证因子
            if st.button("🔍 验证因子"):
                validation = factor_manager.validate_factor(selected_factor)
                if validation["valid"]:
                    st.success(f"✅ {validation.get('message', '验证通过')}")
                else:
                    st.error(f"❌ {validation.get('error', '验证失败')}")
    else:
        st.info("没有找到符合条件的因子")


def show_custom_factor_editor(factor_manager):
    """显示自定义因子编辑器"""
    st.markdown("### ✏️ 自定义因子编辑器")
    
    tab1, tab2, tab3 = st.tabs(["➕ 创建因子", "📝 编辑因子", "📋 因子模板"])
    
    with tab1:
        show_create_factor(factor_manager)
    
    with tab2:
        show_edit_factor(factor_manager)
    
    with tab3:
        show_factor_templates(factor_manager)


def show_create_factor(factor_manager):
    """显示创建因子界面"""
    st.markdown("#### ➕ 创建新因子")
    
    with st.form("create_factor_form"):
        # 基本信息
        col1, col2 = st.columns(2)
        
        with col1:
            factor_name = st.text_input("因子名称*", placeholder="例如: MY_MOMENTUM")
            factor_category = st.text_input("因子类别", placeholder="例如: 动量因子")
        
        with col2:
            factor_direction = st.selectbox("因子方向", ["正向", "负向"], index=0, key="factor_direction_create")
        
        # 因子表达式
        st.markdown("**因子表达式***")
        expression = st.text_area(
            "输入因子表达式",
            placeholder="例如: Ref($close, 5)/$close - 1",
            height=100
        )
        
        # 描述
        description = st.text_area(
            "因子描述",
            placeholder="描述因子的计算逻辑和用途...",
            height=80
        )
        
        # 提交按钮
        col1, col2 = st.columns([1, 1])
        
        with col1:
            submitted = st.form_submit_button("🚀 创建因子", type="primary", width='stretch')
        
        with col2:
            if st.form_submit_button("🔍 验证表达式", width='stretch'):
                if expression:
                    validation = factor_manager.custom_factors.validate_factor_expression(expression)
                    if validation["valid"]:
                        st.success(f"✅ {validation.get('message', '表达式验证通过')}")
                    else:
                        st.error(f"❌ {validation.get('error', '表达式验证失败')}")
                else:
                    st.warning("请先输入表达式")
    
    # 处理创建
    if submitted and factor_name and expression:
        result = factor_manager.custom_factors.create_custom_factor(
            name=factor_name,
            expression=expression,
            description=description,
            category=factor_category or "自定义因子",
            direction=factor_direction
        )
        
        if result["success"]:
            st.success(result["message"])
            st.balloons()
        else:
            st.error(result["error"])
    
    # 表达式帮助
    with st.expander("📖 表达式语法帮助"):
        st.markdown("""
        **基本字段:**
        - `$open` - 开盘价
        - `$high` - 最高价
        - `$low` - 最低价
        - `$close` - 收盘价
        - `$volume` - 成交量
        - `$vwap` - 成交量加权平均价
        - `$amount` - 成交额
        
        **常用函数:**
        - `Ref($close, n)` - n日前收盘价
        - `Mean($close, n)` - n日移动平均
        - `Std($close, n)` - n日标准差
        - `Max($high, n)` - n日最高价
        - `Min($low, n)` - n日最低价
        - `Corr($close, $volume, n)` - n日相关系数
        
        **数学运算:**
        - `+ - * /` - 基本四则运算
        - `> < >= <= == !=` - 比较运算
        
        **注意事项:**
        - 除法运算建议添加 `+1e-12` 防止除零
        - 所有函数名使用大写字母开头
        """)


def show_edit_factor(factor_manager):
    """显示编辑因子界面"""
    st.markdown("#### 📝 编辑自定义因子")
    
    # 获取自定义因子列表
    custom_factors = factor_manager.custom_factors.list_custom_factors()
    
    if not custom_factors:
        st.info("还没有创建自定义因子")
        return
    
    # 选择要编辑的因子
    factor_names = [f["name"] for f in custom_factors]
    selected_factor = st.selectbox("选择要编辑的因子", options=factor_names, key="edit_factor_select")
    
    if selected_factor:
        factor_info = factor_manager.custom_factors.get_custom_factor(selected_factor)
        
        if factor_info:
            with st.form("edit_factor_form"):
                # 基本信息
                col1, col2 = st.columns(2)
                
                with col1:
                    new_name = st.text_input("因子名称", value=factor_info["name"])
                    new_category = st.text_input("因子类别", value=factor_info.get("category", ""))
                
                with col2:
                    new_direction = st.selectbox(
                        "因子方向",
                        ["正向", "负向"],
                        index=0 if factor_info.get("direction") == "正向" else 1,
                        key="edit_factor_direction"
                    )
                
                # 因子表达式
                st.markdown("**因子表达式**")
                new_expression = st.text_area(
                    "因子表达式",
                    value=factor_info["expression"],
                    height=100
                )
                
                # 描述
                st.markdown("**因子描述**")
                new_description = st.text_area(
                    "因子描述",
                    value=factor_info.get("description", ""),
                    height=80
                )
                
                # 按钮
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    if st.form_submit_button("💾 保存修改", type="primary", width='stretch'):
                        result = factor_manager.custom_factors.update_custom_factor(
                            name=selected_factor,
                            expression=new_expression,
                            description=new_description,
                            category=new_category,
                            direction=new_direction
                        )
                        
                        if result["success"]:
                            st.success(result["message"])
                        else:
                            st.error(result["error"])
                
                with col2:
                    if st.form_submit_button("🔍 验证表达式", width='stretch'):
                        validation = factor_manager.custom_factors.validate_factor_expression(new_expression)
                        if validation["valid"]:
                            st.success(f"✅ {validation.get('message', '验证通过')}")
                        else:
                            st.error(f"❌ {validation.get('error', '验证失败')}")
                
                with col3:
                    if st.form_submit_button("🗑️ 删除因子", type="secondary", width='stretch'):
                        result = factor_manager.custom_factors.delete_custom_factor(selected_factor)
                        if result["success"]:
                            st.success(result["message"])
                            st.rerun()
                        else:
                            st.error(result["error"])


def show_factor_templates(factor_manager):
    """显示因子模板"""
    st.markdown("#### 📋 因子模板")
    
    templates = factor_manager.custom_factors.get_factor_templates()
    
    if not templates:
        st.info("没有可用的因子模板")
        return
    
    # 选择模板
    template_name = st.selectbox("选择因子模板", options=list(templates.keys()), key="template_select")
    
    if template_name:
        template = templates[template_name]
        
        # 显示模板信息
        st.markdown(f"**模板名称**: {template['name']}")
        st.markdown(f"**描述**: {template['description']}")
        st.markdown(f"**表达式**: `{template['expression']}`")
        
        # 参数配置
        if template.get("parameters"):
            st.markdown("**参数配置**")
            
            params = {}
            for param_name, param_config in template["parameters"].items():
                if param_config["type"] == "int":
                    params[param_name] = st.slider(
                        param_config["description"],
                        min_value=param_config.get("min", 1),
                        max_value=param_config.get("max", 60),
                        value=param_config.get("default", 5)
                    )
            
            # 应用模板
            if st.button("🚀 应用模板", type="primary"):
                result = factor_manager.custom_factors.apply_template(template_name, params)
                
                if result["success"]:
                    st.success("模板应用成功")
                    st.markdown(f"**生成的表达式**: `{result['expression']}`")
                    
                    # 显示创建因子表单
                    with st.form("create_from_template"):
                        factor_name = st.text_input("因子名称", value=f"CUSTOM_{template_name}")
                        description = st.text_area("因子描述", value=result["description"])
                        
                        if st.form_submit_button("创建因子", type="primary"):
                            create_result = factor_manager.custom_factors.create_custom_factor(
                                name=factor_name,
                                expression=result["expression"],
                                description=description,
                                category="模板因子",
                                direction="正向"
                            )
                            
                            if create_result["success"]:
                                st.success(create_result["message"])
                                st.balloons()
                            else:
                                st.error(create_result["error"])
                else:
                    st.error(result["error"])


def show_factor_calculation(factor_manager):
    """显示因子计算界面"""
    st.markdown("### 🧮 因子计算")
    
    # 检查是否有数据
    if 'current_data' not in st.session_state:
        st.warning("请先在'数据管理'页面获取数据")
        return
    
    data_info = st.session_state.data_info
    
    # 选择因子
    available_factors = factor_manager.get_available_factors()
    factor_names = list(available_factors.keys())
    
    selected_factors = st.multiselect(
        "选择要计算的因子",
        options=factor_names,
        default=factor_names[:5] if len(factor_names) >= 5 else factor_names
    )
    
    if selected_factors:
        st.markdown(f"**选择了 {len(selected_factors)} 个因子**")
        
        # 计算按钮
        if st.button("🧮 开始计算", type="primary"):
            with st.spinner("正在计算因子..."):
                try:
                    # 计算因子
                    factor_results = factor_manager.calculate_multiple_factors(
                        factor_names=selected_factors,
                        instruments=data_info['stocks'],
                        start_date=data_info['start_date'],
                        end_date=data_info['end_date'],
                        freq=data_info['freq']
                    )
                    
                    if factor_results:
                        st.success(f"成功计算 {len(factor_results)} 个因子")
                        
                        # 保存结果到会话状态
                        st.session_state.factor_results = factor_results
                        
                        # 显示计算结果概览
                        st.markdown("#### 📊 计算结果概览")
                        
                        for factor_name, factor_data in factor_results.items():
                            with st.expander(f"因子: {factor_name}"):
                                col1, col2, col3, col4 = st.columns(4)
                                
                                with col1:
                                    st.metric("数据行数", f"{len(factor_data):,}")
                                
                                with col2:
                                    st.metric("数据列数", len(factor_data.columns))
                                
                                with col3:
                                    missing_rate = factor_data.isnull().sum().sum() / factor_data.size * 100
                                    st.metric("缺失率", f"{missing_rate:.2f}%")
                                
                                with col4:
                                    st.metric("股票数量", len(data_info['stocks']))
                                
                                # 显示前几行数据
                                st.dataframe(factor_data.head(), width='stretch')
                                
                                # 简单统计
                                if not factor_data.empty:
                                    stats = factor_data.describe()
                                    st.dataframe(stats, width='stretch')
                    else:
                        st.error("因子计算失败")
                        
                except Exception as e:
                    st.error(f"计算过程中发生错误: {str(e)}")
    
    # 显示已计算的结果
    if 'factor_results' in st.session_state:
        st.markdown("#### 📋 已计算的因子")
        
        factor_results = st.session_state.factor_results
        
        # 选择因子查看详情
        selected_result = st.selectbox(
            "选择因子查看详情",
            options=list(factor_results.keys()),
            key="factor_calculation_result_select"
        )

        if selected_result:
            factor_data = factor_results[selected_result]
            
            # 显示因子数据
            st.dataframe(factor_data, width='stretch')
            
            # 因子分布图
            if not factor_data.empty:
                st.markdown("#### 📈 因子分布")
                
                # 选择股票查看分布
                stock_names = list(factor_data.columns)
                selected_stock = st.selectbox("选择股票", options=stock_names, key="factor_calculation_stock_select")
                
                if selected_stock:
                    stock_factor = factor_data[selected_stock].dropna()
                    
                    if len(stock_factor) > 0:
                        fig = go.Figure()
                        fig.add_trace(go.Histogram(
                            x=stock_factor,
                            nbinsx=50,
                            name='因子值分布'
                        ))
                        fig.update_layout(
                            title=f'{selected_stock} - {selected_result} 因子分布',
                            xaxis_title='因子值',
                            yaxis_title='频次',
                            height=400
                        )
                        st.plotly_chart(fig, width='stretch', key=f"factor_distribution_{selected_result}_{selected_stock}")
                        
                        # 时间序列图
                        fig2 = go.Figure()
                        fig2.add_trace(go.Scatter(
                            x=stock_factor.index,
                            y=stock_factor,
                            mode='lines',
                            name='因子值'
                        ))
                        fig2.update_layout(
                            title=f'{selected_stock} - {selected_result} 时间序列',
                            xaxis_title='日期',
                            yaxis_title='因子值',
                            height=400
                        )
                        st.plotly_chart(fig2, width='stretch', key=f"factor_timeseries_{selected_result}_{selected_stock}")


def show_factor_analysis(factor_manager):
    """显示因子分析界面"""
    st.markdown("### 📊 因子分析")
    
    # 检查是否有因子结果
    if 'factor_results' not in st.session_state:
        st.warning("请先在'因子计算'页面计算因子")
        return
    
    factor_results = st.session_state.factor_results
    
    # 选择要分析的因子
    selected_factor = st.selectbox(
        "选择要分析的因子",
        options=list(factor_results.keys()),
        key="factor_analysis_select"
    )
    
    if selected_factor:
        factor_data = factor_results[selected_factor]
        
        if not factor_data.empty:
            # 基本统计
            st.markdown("#### 📈 基本统计分析")
            
            # 展平数据进行统计
            all_values = factor_data.values.flatten()
            all_values = all_values[~np.isnan(all_values)]
            
            if len(all_values) > 0:
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    st.metric("均值", f"{np.mean(all_values):.4f}")
                
                with col2:
                    st.metric("标准差", f"{np.std(all_values):.4f}")
                
                with col3:
                    st.metric("最小值", f"{np.min(all_values):.4f}")
                
                with col4:
                    st.metric("最大值", f"{np.max(all_values):.4f}")
                
                # 分布图
                fig = go.Figure()
                fig.add_trace(go.Histogram(
                    x=all_values,
                    nbinsx=50,
                    name='因子值分布'
                ))
                fig.update_layout(
                    title=f'{selected_factor} - 整体分布',
                    xaxis_title='因子值',
                    yaxis_title='频次',
                    height=400
                )
                st.plotly_chart(fig, width='stretch', key=f"factor_analysis_distribution_{selected_factor}")
                
                # 分股票分析
                st.markdown("#### 📊 分股票分析")
                
                stock_names = list(factor_data.columns)
                selected_stock = st.selectbox("选择股票", options=stock_names, key="factor_analysis_stock_select")
                
                if selected_stock:
                    stock_factor = factor_data[selected_stock].dropna()
                    
                    if len(stock_factor) > 0:
                        # 统计信息
                        stats = stock_factor.describe()
                        st.dataframe(stats, width='stretch')
                        
                        # 时间序列
                        fig2 = go.Figure()
                        fig2.add_trace(go.Scatter(
                            x=stock_factor.index,
                            y=stock_factor,
                            mode='lines',
                            name='因子值'
                        ))
                        fig2.update_layout(
                            title=f'{selected_stock} - {selected_factor} 时间序列',
                            xaxis_title='日期',
                            yaxis_title='因子值',
                            height=400
                        )
                        st.plotly_chart(fig2, width='stretch', key=f"factor_analysis_timeseries_{selected_factor}_{selected_stock}")
        else:
            st.error("因子数据为空")