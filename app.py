import streamlit as st
import plotly.graph_objects as go
import numpy as np
import time

st.set_page_config(layout="wide", page_title="LEO PNT SITL 仿真台")

st.title("LEO PNT 软件在环 (SITL) 仿真台")
st.markdown("说明：后台运行高维 EKF 状态空间方程，包含完整的雅可比矩阵求导与协方差更新。前端仅作数据可视化呈现。")

with st.spinner("系统正在后台执行 EKF 预解算及协方差演化推演，请稍候..."):
    from physics_engine import fetch_and_simulate_ekf
    # 这一步会跑满 CPU，但在 @st.cache_data 保护下，后续刷新是瞬间的
    trajectories, dynamic_positions, sim_data = fetch_and_simulate_ekf(total_seconds=600, dt=1.0)

col_ctrl, col_status = st.columns([1, 2])
with col_ctrl:
    start_sim = st.button("运行仿真回放", type="primary")
with col_status:
    status_text = st.empty()

col_left, col_right = st.columns(2)
with col_left:
    st.subheader("全局视角：铱星构型映射")
    earth_placeholder = st.empty()
with col_right:
    st.subheader("局部视角：2D 载体轨迹与 EKF 收敛对比")
    traj_placeholder = st.empty()

if start_sim:
    # 提取预解算的数据
    t = sim_data['time']
    true_x, true_y = sim_data['true_x'], sim_data['true_y']
    ins_x, ins_y = sim_data['ins_x'], sim_data['ins_y']
    leo_x, leo_y = sim_data['leo_x'], sim_data['leo_y']
    
    total_steps = len(t)
    
    # 预建地球基底
    u, v = np.mgrid[0:2*np.pi:40j, 0:np.pi:20j]
    r_earth = 6371
    x_earth = r_earth * np.cos(u)*np.sin(v)
    y_earth = r_earth * np.sin(u)*np.sin(v)
    z_earth = r_earth * np.cos(v)

    # 回放循环
    for step in range(0, total_steps, 5): # 步长为5，加速回放
        
        # 状态机文字提示
        if step < 100:
            status_text.info("状态：GPS RTK 固定解 (强观测)")
        elif step < 300:
            status_text.error("状态：GPS 拒止，纯惯导航位推算 (协方差膨胀)")
        else:
            status_text.success("状态：LEO 多普勒盲解激活，雅可比观测矩阵纠偏中")
            
        # 1. 更新地球 (复用轻量化帧)
        frame_idx = (step // 5) % 100
        fig_earth = go.Figure()
        fig_earth.add_trace(go.Surface(x=x_earth, y=y_earth, z=z_earth, colorscale='Blues', opacity=0.1, showscale=False, hoverinfo='none'))
        
        # 仅画部分轨道线以防卡顿
        for traj in trajectories[::5]: 
            fig_earth.add_trace(go.Scatter3d(x=traj['x'], y=traj['y'], z=traj['z'], mode='lines', line=dict(color='rgba(0, 255, 255, 0.1)', width=1), showlegend=False, hoverinfo='none'))
            
        sats = dynamic_positions[frame_idx]
        fig_earth.add_trace(go.Scatter3d(
            x=[p['x'] for p in sats], y=[p['y'] for p in sats], z=[p['z'] for p in sats],
            mode='markers', marker=dict(size=3, color='#00ffcc'), showlegend=False, hoverinfo='none'
        ))
        fig_earth.update_layout(scene=dict(xaxis=dict(visible=False), yaxis=dict(visible=False), zaxis=dict(visible=False), aspectmode='data'), margin=dict(l=0, r=0, b=0, t=0), height=450, template="plotly_dark")
        earth_placeholder.plotly_chart(fig_earth, use_container_width=True)
        
        # 2. 更新 2D 轨迹对比
        fig_traj = go.Figure()
        
        # 真实基准线 (灰色)
        fig_traj.add_trace(go.Scatter(x=true_x[:step], y=true_y[:step], mode='lines', name='基准真值', line=dict(color='gray', dash='dash')))
        
        # 纯惯导发散线 (红色，用于对比)
        if step >= 100:
            fig_traj.add_trace(go.Scatter(x=ins_x[100:step], y=ins_y[100:step], mode='lines', name='纯惯导发散', line=dict(color='rgba(255, 0, 0, 0.5)')))
            
        # 带有 LEO 辅助的 EKF 线 (青色)
        fig_traj.add_trace(go.Scatter(x=leo_x[:step], y=leo_y[:step], mode='lines', name='EKF (LEO SoOP)', line=dict(color='#00ffcc', width=3)))
        
        # 固定坐标轴范围，防止画面跳动
        fig_traj.update_layout(xaxis=dict(range=[-1000, 1000]), yaxis=dict(range=[-1000, 1000]), height=450, template="plotly_dark", margin=dict(l=0, r=0, b=0, t=0))
        traj_placeholder.plotly_chart(fig_traj, use_container_width=True)
        
        # 极致控制前端渲染节奏 (此处的括号已修复)
        time.sleep(0.01)

else:
    earth_placeholder.info("等待启动...")
    traj_placeholder.info("等待启动...")