# 🛸 VISDRONE 实验室：动态跳帧算法数学原理

本系统通过**时域冗余压缩（Temporal Redundancy Compression）**技术，实现在不显著损失检测精度的前提下，大幅提升无人机视频流的处理速度。

---

## 1. 核心评估指标

### 1.1 加速比 (Speedup Ratio)

加速比定义为系统在基准模式（Baseline）与动态模式（Dynamic）下处理同一段视频的效率比值。

$$
S = \frac{FPS_{dynamic}}{FPS_{baseline}} = \frac{T_{baseline}}{T_{dynamic}}
$$

其中：

* **$T_{baseline}$**：对视频每一帧进行全量深度学习推理的总耗时。
* **$T_{dynamic}$**：采用跳帧与缓存策略后的总耗时。

### 1.2 检测保持率 (Detection Retention Rate)

用于衡量压缩算法对原始模型性能的保持程度：

$$
R_{det} = \frac{\sum_{i=1}^{N} C_{dyn, i}}{\sum_{i=1}^{N} C_{base, i}} \times 100\%
$$

* **$N$**：总帧数。
* **$C_i$**：第 **$i$** 帧检测到的目标数量。

---

## 2. 动态决策逻辑

算法对每一帧 **$F_t$** 的处理逻辑基于一个分段决策函数 **$D(F_t)$**：

$$
D(F_t) = 
\begin{cases} 
\text{Inference} & \text{if } (t \pmod k = 0) \lor (\Delta F_t > \tau) \\
\text{Cache} & \text{otherwise}
\end{cases}
$$

### 2.1 周期性约束 (Periodic Constraint)

设定固定步长 **$k$**（代码中 **$k=5$**），确保模型至少每 **$k$** 帧进行一次全量推理，防止误差累计。

### 2.2 像素差分阈值 (Pixel Difference Threshold)

通过计算当前帧与上一关键帧的**归一化二值化差异**来判断画面运动强度：

1. **灰度化与差分** ：**$\text{Diff} = |Gray(F_t) - Gray(F_{t-1})|$**
2. **二值化** ：**$B(x,y) = \begin{cases} 1 & \text{if } \text{Diff}(x,y) > \theta \\ 0 & \text{otherwise} \end{cases}$** （代码中 **$\theta = 25$**）
3. 变化率计算：
   $$
   \Delta F_t = \frac{\sum_{x,y} B(x,y)}{W \times H}
   $$
4. **判定** ：当 **$\Delta F_t < \tau$**（代码中 **$\tau = 0.03$**）时，判定为画面静止，激活缓存模式。

---

## 3. 耗时构成分析

### 3.1 基准模式耗时

$$
T_{baseline} = \sum_{i=1}^{N} (t_{infer} + t_{decode})
$$

### 3.2 动态模式耗时

$$
T_{dynamic} = \sum_{i=1}^{N} (t_{decode} + t_{logic}) + \sum_{j \in \text{KeyFrames}} t_{infer}
$$

由于 $t_{logic} \ll t_{infer}$，且关键帧数量通常仅为总帧数的 $20\% \sim 40\%$，因此：

$$
T_{dynamic} \approx (0.2 \sim 0.4) \times T_{baseline}
$$

由此产生约为 $2.5 \times$ 的理论加速极限。

---

## 4. 误差来源 (Error Analysis)

若 $\Delta F_t < \tau$ 但画面中存在微小目标移动，则会产生位置偏移误差 $\epsilon$：

$$
\epsilon = |P_{actual} - P_{cached}|
$$

本算法通过 $k=5$ 的强制刷新逻辑，将最大漂移误差限制在 $k-1$ 帧以内，确保了在高速处理下的视觉可靠性。



$$
x_{center} = \frac{bbox_{left} + \frac{width}{2}}{img_{width}}
$$
