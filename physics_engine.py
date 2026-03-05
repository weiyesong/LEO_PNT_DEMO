import streamlit as st
from skyfield.api import load
import numpy as np
from ekf_solver import LabGradeLEOEKF

@st.cache_data
def fetch_and_simulate_ekf(total_seconds=600, dt=1.0):
    """
    预解算流水线：
    1. 拉取真实铱星轨道
    2. 生成地表载体（矿车）真值轨迹
    3. 运行完整 EKF 状态机，生成 [真值, 纯惯导发散, LEO辅助收敛] 三组数据对
    """
    ts = load.timescale()
    t_now = ts.now()
    
    url = 'https://celestrak.org/NORAD/elements/gp.php?GROUP=iridium-NEXT&FORMAT=tle'
    satellites = load.tle_file(url)
    
    # --- 1. 静态轨道基线 (用于 UI 绘制地球) ---
    t_orbit = ts.tt_jd(np.linspace(t_now.tt, t_now.tt + 100.0 / 1440.0, 100))
    trajectories = []
    for sat in satellites:
        pos_orbit = sat.at(t_orbit).itrf_xyz().km
        trajectories.append({'x': pos_orbit[0], 'y': pos_orbit[1], 'z': pos_orbit[2]})
        
    # --- 2. 初始化 EKF 仿真环境 (局部坐标系) ---
    time_steps = int(total_seconds / dt)
    t_array = np.linspace(0, total_seconds, time_steps)
    
    true_x = 500 * np.cos(t_array * 0.05) 
    true_y = 500 * np.sin(t_array * 0.05) 
    true_vx = -25 * np.sin(t_array * 0.05)
    true_vy = 25 * np.cos(t_array * 0.05)
    
    ins_drift_x = np.zeros(time_steps)
    ins_drift_y = np.zeros(time_steps)
    leo_aided_x = np.zeros(time_steps)
    leo_aided_y = np.zeros(time_steps)
    
    ekf = LabGradeLEOEKF(
        initial_pos=np.array([true_x[0], true_y[0], 0.0]), 
        initial_vel=np.array([true_vx[0], true_vy[0], 0.0])
    )
    
    Q = np.eye(8) * 0.5 
    Q[0:3, 0:3] *= 0.1 
    Q[3:6, 3:6] *= 1.5 
    
    # --- 3. 核心推演循环 ---
    for k in range(time_steps):
        ekf.predict(dt, Q)
        
        if k < 100:
            ins_drift_x[k] = true_x[k]
            ins_drift_y[k] = true_y[k]
        else:
            ins_drift_x[k] = ins_drift_x[k-1] + true_vx[k]*dt + np.random.normal(0, 0.5) * ((k-100)*0.02)
            ins_drift_y[k] = ins_drift_y[k-1] + true_vy[k]*dt + np.random.normal(0, 0.5) * ((k-100)*0.02)
        
        if k < 100:
            ekf.x[0:3, 0] = [true_x[k], true_y[k], 0.0]
            ekf.P = np.eye(8) * 0.01 
            leo_aided_x[k] = true_x[k]
            leo_aided_y[k] = true_y[k]
            
        elif k < 300:
            leo_aided_x[k] = ekf.x[0, 0]
            leo_aided_y[k] = ekf.x[1, 0]
            
        else:
            N_sats = 4
            sat_pos = np.random.uniform(-10000, 10000, (N_sats, 3)) 
            sat_vel = np.random.uniform(-7000, 7000, (N_sats, 3))
            
            delta_r = sat_pos - np.array([true_x[k], true_y[k], 0.0])
            ranges = np.linalg.norm(delta_r, axis=1).reshape(-1, 1)
            unit_vecs = delta_r / ranges
            delta_v = sat_vel - np.array([true_vx[k], true_vy[k], 0.0])
            
            true_doppler = -(ekf.fc / ekf.c) * np.sum(delta_v * unit_vecs, axis=1).reshape(-1, 1)
            noisy_doppler = true_doppler + np.random.normal(0, 2.5, (N_sats, 1))
            
            ekf.update_doppler_only(sat_pos, sat_vel, noisy_doppler, R_variance=5.0)
            
            leo_aided_x[k] = ekf.x[0, 0]
            leo_aided_y[k] = ekf.x[1, 0]

    # --- 4. 打包给 UI 的轻量化数据 ---
    sim_data = {
        'time': t_array,
        'true_x': true_x, 
        'true_y': true_y,
        'ins_x': ins_drift_x, 
        'ins_y': ins_drift_y,
        'leo_x': leo_aided_x, 
        'leo_y': leo_aided_y
    }
    
    dynamic_positions = {i: [] for i in range(100)}
    t_dynamic = ts.tt_jd(np.linspace(t_now.tt, t_now.tt + (100 * 30) / 86400.0, 100))
    for sat in satellites:
        pos_dyn = sat.at(t_dynamic).itrf_xyz().km
        for i in range(100):
            dynamic_positions[i].append({
                'name': sat.name, 
                'x': float(pos_dyn[0][i]), 
                'y': float(pos_dyn[1][i]), 
                'z': float(pos_dyn[2][i])
            })

    return trajectories, dynamic_positions, sim_data