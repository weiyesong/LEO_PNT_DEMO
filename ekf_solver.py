import numpy as np

class LabGradeLEOEKF:
    def __init__(self, initial_pos, initial_vel):
        # 状态向量 x: [x, y, z, vx, vy, vz, 钟差, 钟漂] (8x1)
        self.x = np.zeros((8, 1))
        self.x[0:3, 0] = initial_pos
        self.x[3:6, 0] = initial_vel
        
        # 初始协方差矩阵 P (8x8)
        self.P = np.eye(8) * 100.0 
        self.P[6:8, 6:8] *= 1e6 # 钟差钟漂初始不确定度极大
        
        # 物理常数
        self.c = 299792458.0 # 光速 m/s
        self.fc = 1626e6     # 铱星中心频率 1626 MHz
        
    def predict(self, dt, Q_matrix):
        """纯运动学与时钟模型状态外推"""
        # 状态转移矩阵 F (8x8)
        F = np.eye(8)
        F[0:3, 3:6] = np.eye(3) * dt
        F[6, 7] = dt
        
        self.x = F @ self.x
        self.P = F @ self.P @ F.T + Q_matrix

    def update_doppler_only(self, sat_positions, sat_velocities, measured_dopplers, R_variance):
        """
        核心壁垒：基于多颗铱星多普勒频移的矩阵化 EKF 更新
        sat_positions: (N, 3) N颗可见卫星的ECEF坐标
        sat_velocities: (N, 3) N颗可见卫星的ECEF速度
        measured_dopplers: (N, 1) 接收机测量到的带噪多普勒频移
        """
        N = sat_positions.shape[0]
        if N < 3:
            return # 卫星数不足，无法有效收敛
            
        r_rcv = self.x[0:3, 0]
        v_rcv = self.x[3:6, 0]
        clock_drift = self.x[7, 0]
        
        # 1. 向量化计算预测的多普勒与几何参数 (避免低效 for 循环)
        delta_r = sat_positions - r_rcv # (N, 3)
        ranges = np.linalg.norm(delta_r, axis=1).reshape(-1, 1) # (N, 1)
        unit_vectors = delta_r / ranges # (N, 3) 视线向量
        
        delta_v = sat_velocities - v_rcv # (N, 3)
        # 行向量点乘: (N, 1)
        radial_vel = np.sum(delta_v * unit_vectors, axis=1).reshape(-1, 1) 
        
        # 预测的理论多普勒值 h(x)
        expected_dopplers = -(self.fc / self.c) * radial_vel + clock_drift
        
        # 2. 构建雅可比矩阵 H (N x 8)
        H = np.zeros((N, 8))
        
        # 对速度的偏导 (N x 3)
        H[:, 3:6] = (self.fc / self.c) * unit_vectors
        
        # 对位置的偏导 (N x 3) - 极其复杂的空间几何偏导
        for i in range(N):
            term1 = delta_v[i]
            term2 = radial_vel[i, 0] * unit_vectors[i]
            H[i, 0:3] = -(self.fc / self.c) / ranges[i, 0] * (term1 - term2)
            
        # 对钟漂的偏导 (N x 1)
        H[:, 7] = 1.0
        
        # 3. 标准卡尔曼矩阵计算 (K增益与状态修正)
        R = np.eye(N) * R_variance
        S = H @ self.P @ H.T + R                 # 创新协方差 (N x N)
        K = self.P @ H.T @ np.linalg.inv(S)      # 卡尔曼增益 (8 x N)
        
        innovation = measured_dopplers - expected_dopplers # 残差 (N x 1)
        
        self.x = self.x + K @ innovation         # 状态强行拉回
        self.P = (np.eye(8) - K @ H) @ self.P    # 不确定度塌缩