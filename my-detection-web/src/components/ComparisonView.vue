<template>
  <div class="lab-container">
    <div class="nav-bar">
      <div class="title">VISDRONE <span>实验室</span></div>
      <div class="actions">
        <el-select v-model="selectedFile" placeholder="选择视频" style="width: 200px; margin-right: 10px">
          <el-option v-for="f in videoList" :key="f" :label="f" :value="f" />
        </el-select>
        <el-button type="primary" :loading="loading" @click="handleAnalyze">启动分析</el-button>
        <el-button @click="fetchList">刷新列表</el-button>
      </div>
    </div>

    <el-row :gutter="20" style="padding: 20px">
      <el-col :span="15">
        <el-card shadow="never" class="video-card" :body-style="{ padding: '0px' }">
          <div class="video-container" ref="container">
            <video ref="videoPlayer" :src="results?.videoUrl" controls @timeupdate="updateFrame" @loadedmetadata="syncCanvasSize" />
            <canvas ref="overlay" class="overlay-canvas" />

            <div v-if="results" class="stats-panel-wrapper" :class="{ 'is-collapsed': !showStats }">
                <div class="stats-content">
                <div class="stat-row">
                    <el-tag size="small" effect="dark" color="#ff4d4f">Base: {{ results.baseline.fps }}</el-tag>
                    <el-tag size="small" effect="dark" color="#52c41a">Dyn: {{ results.dynamic.fps }}</el-tag>
                </div>

                <div class="control-row">
                    <el-checkbox v-model="showBase" size="small"><span class="check-text" style="color: #ff4d4f">渲染基准 (红)</span></el-checkbox>
                    <el-checkbox v-model="showDyn" size="small"><span class="check-text" style="color: #52c41a">渲染动态 (绿)</span></el-checkbox>
                </div>

                <div class="source-tag" :class="isCached ? 'is-cache' : 'is-infer'" style="margin-top: 10px">
                    {{ isCached ? '♻️ 缓存重用' : '⚡ 实时推理' }}
                </div>
                </div>
                
                <div class="toggle-btn" @click="showStats = !showStats">
                <el-icon>
                    <Setting v-if="!showStats" />
                    <ArrowLeft v-else />
                </el-icon>
                </div>
            </div>
            </div>
        </el-card>
        
        <el-card class="chart-box" shadow="never">
          <template #header><span>实时检测数波动图</span></template>
          <div ref="chartRef" style="height: 250px"></div>
        </el-card>
      </el-col>

      <el-col :span="9">
        <el-card header="算法性能对比" class="data-card">
          <el-row :gutter="10">
            <el-col :span="12">
              <div class="stat-item">
                <div class="label">加速比</div>
                <div class="value green">{{ speedup }}x</div>
              </div>
            </el-col>
            <el-col :span="12">
              <div class="stat-item">
                <div class="label">检测保持率</div>
                <div class="value blue">{{ detectionRatio }}%</div>
              </div>
            </el-col>
          </el-row>
          
          <el-divider />

          <div class="total-stats">
            <div class="label" style="margin-bottom: 10px; font-weight: bold">目标总量统计 (Total Detections)</div>
            <div ref="statsChartRef" style="height: 180px"></div>
          </div>

          <el-divider />
          
          <div class="metric-row">
            <div class="label">渲染控制</div>
            <div class="controls">
              <el-checkbox v-model="showBase">常规检测 (红)</el-checkbox>
              <el-checkbox v-model="showDyn">动态压缩 (绿)</el-checkbox>
            </div>
          </div>
        </el-card>

        <el-card header="当前帧明细" class="data-card" style="margin-top: 20px">
          <el-table :data="currentObjects" height="200" size="small" stripe>
            <el-table-column prop="class" label="类别" />
            <el-table-column prop="conf" label="置信度">
              <template #default="scope">{{ (scope.row.conf * 100).toFixed(1) }}%</template>
            </el-table-column>
            <el-table-column label="来源">
              <template #default="scope">
                <el-tag size="small" :type="scope.row.source === 'cache' ? 'warning' : 'success'">
                  {{ scope.row.source === 'cache' ? '缓存' : '推理' }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, computed, nextTick } from 'vue';
import { ElMessage } from 'element-plus';
import axios from 'axios';
import * as echarts from 'echarts';

const API_BASE = 'http://localhost:8000';
const videoList = ref([]);
const selectedFile = ref('');
const results = ref(null);
const loading = ref(false);
const videoPlayer = ref(null);
const overlay = ref(null);
const chartRef = ref(null);
const statsChartRef = ref(null);
let myChart = null;
let statsChart = null;

const showBase = ref(true);
const showDyn = ref(true);
const currentFrameIdx = ref(0);
const showStats = ref(true);
// --- 计算属性 ---

const speedup = computed(() => {
  if (!results.value?.baseline?.fps) return '1.0';
  return (results.value.dynamic.fps / results.value.baseline.fps).toFixed(2);
});

// 计算动态检测相对于基准检测的保持率
const detectionRatio = computed(() => {
  if (!results.value) return '0';
  const baseCount = results.value.baseline.frames.flat().length;
  const dynCount = results.value.dynamic.frames.flat().length;
  return ((dynCount / baseCount) * 100).toFixed(1);
});

const isCached = computed(() => {
  const frames = results.value?.dynamic?.frames;
  return frames ? frames[currentFrameIdx.value]?.[0]?.source === 'cache' : false;
});

const currentObjects = computed(() => {
  return results.value?.dynamic?.frames[currentFrameIdx.value] || [];
});

// --- 方法 ---

const fetchList = async () => {
  const res = await axios.get(`${API_BASE}/api/video/list`);
  videoList.value = res.data;
};

const syncCanvasSize = () => {
  const v = videoPlayer.value;
  const canvas = overlay.value;
  if (!v || !canvas) return;
  canvas.width = v.clientWidth;
  canvas.height = v.clientHeight;
};

const handleAnalyze = async () => {
  if (!selectedFile.value) return ElMessage.warning("请选择视频");
  loading.value = true;
  try {
    const res = await axios.post(`${API_BASE}/api/video/process?fileName=${encodeURIComponent(selectedFile.value)}`);
    results.value = res.data;
    nextTick(() => {
      syncCanvasSize();
      initChart();
      initStatsChart(); // 初始化总量统计图
    });
    ElMessage.success("分析成功");
  } catch (err) {
    ElMessage.error("后端处理失败");
  } finally {
    loading.value = false;
  }
};

const updateFrame = () => {
  if (!videoPlayer.value || !results.value || !results.value.totalFrames) return;
  const v = videoPlayer.value;
  currentFrameIdx.value = Math.floor((v.currentTime / v.duration) * (results.value.totalFrames - 1));
  draw();
};

const draw = () => {
  const canvas = overlay.value;
  const video = videoPlayer.value;
  if (!canvas || !video || !results.value) return;

  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  const sx = canvas.width / video.videoWidth;
  const sy = canvas.height / video.videoHeight;

  if (showBase.value) {
    ctx.strokeStyle = '#ff4d4f';
    ctx.lineWidth = 2;
    results.value.baseline.frames[currentFrameIdx.value]?.forEach(b => {
      ctx.strokeRect(b.bbox[0]*sx, b.bbox[1]*sy, (b.bbox[2]-b.bbox[0])*sx, (b.bbox[3]-b.bbox[1])*sy);
    });
  }

  if (showDyn.value) {
    results.value.dynamic.frames[currentFrameIdx.value]?.forEach(b => {
      ctx.strokeStyle = b.source === 'cache' ? 'rgba(82, 196, 26, 0.4)' : '#52c41a';
      ctx.lineWidth = 2;
      ctx.strokeRect(b.bbox[0]*sx, b.bbox[1]*sy, (b.bbox[2]-b.bbox[0])*sx, (b.bbox[3]-b.bbox[1])*sy);
    });
  }
};

const initChart = () => {
  if (!myChart) myChart = echarts.init(chartRef.value);
  const baseData = results.value.baseline.frames.map(f => f.length);
  const dynData = results.value.dynamic.frames.map(f => f.length);
  myChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['Baseline', 'Dynamic'] },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: { type: 'category', data: baseData.map((_, i) => i), name: '帧' },
    yAxis: { type: 'value' },
    series: [
      { name: 'Baseline', type: 'line', data: baseData, color: '#ff4d4f', smooth: true, symbol: 'none' },
      { name: 'Dynamic', type: 'line', data: dynData, color: '#52c41a', smooth: true, symbol: 'none' }
    ]
  });
};

// 新增：初始化总量统计饼图/条形图
const initStatsChart = () => {
  if (!statsChart) statsChart = echarts.init(statsChartRef.value);
  
  const totalBase = results.value.baseline.frames.flat().length;
  const totalDyn = results.value.dynamic.frames.flat().length;
  
  statsChart.setOption({
    tooltip: { trigger: 'item' },
    series: [
      {
        name: '检测总量',
        type: 'pie',
        radius: ['50%', '70%'],
        avoidLabelOverlap: false,
        itemStyle: { borderRadius: 10, borderColor: '#fff', borderWidth: 2 },
        label: { show: true, formatter: '{b}: {c}' },
        emphasis: { label: { show: true, fontSize: '16', fontWeight: 'bold' } },
        data: [
          { value: totalBase, name: '基准总数', itemStyle: { color: '#ff4d4f' } },
          { value: totalDyn, name: '动态总数', itemStyle: { color: '#52c41a' } }
        ]
      }
    ]
  });
};

onMounted(() => {
  fetchList();
  window.addEventListener('resize', () => {
    syncCanvasSize();
    myChart?.resize();
    statsChart?.resize();
  });
});
</script>

<style scoped>
/* 全局背景对齐 */
.lab-container { background: #f0f2f5; min-height: 100vh; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }

/* 1. 顶部栏：改用墨绿色调 */
.nav-bar { 
  background: #001529; 
  color: white; 
  padding: 12px 32px; 
  display: flex; 
  justify-content: space-between; 
  align-items: center; 
  box-shadow: 0 2px 12px rgba(0,0,0,0.2); 
}
.title { font-size: 20px; font-weight: 700; letter-spacing: 1px; }
.title span { color: #0a856a; } /* 墨绿点缀 */

/* 2. 按钮风格对齐 */
.main-btn { background-color: #0a856a !important; border-color: #0a856a !important; }
.main-btn:hover { opacity: 0.9; transform: translateY(-1px); }
.ghost-btn { border-color: #0a856a; color: #0a856a; }

/* 3. 玻璃卡片通用样式 */
.glass-card {
  border: 1px solid rgba(255, 255, 255, 0.4);
  background: rgba(255, 255, 255, 0.7) !important;
  backdrop-filter: blur(10px);
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 8px 24px rgba(0,0,0,0.05);
}
.card-title { font-weight: 600; color: #333; }

.video-container { position: relative; background: #000; overflow: hidden; }
video { width: 100%; height: auto; display: block; }
.overlay-canvas { position: absolute; top: 0; left: 0; pointer-events: none; z-index: 5; }

/* 4. 侧边悬浮面板：逻辑动画未改，仅修改颜色 */
.stats-panel-wrapper {
  position: absolute; top: 20px; left: 0; z-index: 100;
  display: flex; align-items: flex-start;
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}
.is-collapsed { transform: translateX(-252px); }

.stats-content {
  width: 220px; padding: 16px;
  background: rgba(0, 21, 41, 0.8); /* 保持深色背景以对比文字 */
  backdrop-filter: blur(12px);
  border-radius: 0 0 8px 0;
  color: white;
}
.toggle-btn {
  /* 使用你提供的亮蓝色半透明 */
  background: rgba(76, 207, 240, 0.562) !important; 
  backdrop-filter: blur(8px); 
  -webkit-backdrop-filter: blur(8px);
  
  width: 40px; /* 统一宽度 */
  height: 40px;
  display: flex; 
  align-items: center; 
  justify-content: center;
  cursor: pointer;
  border-radius: 0 8px 8px 0;
  box-shadow: 2px 0 8px rgba(0,0,0,0.3);
  transition: all 0.3s ease;
}

/* 指标项样式 */
.stat-item { 
  text-align: center;
  padding: 15px;
  /* 增强透明度对比 */
  background: rgba(255, 255, 255, 0.15) !important; 
  backdrop-filter: blur(12px);
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.3);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  transition: transform 0.3s ease;
}
.stat-item .label { font-size: 12px; color: #666; margin-bottom: 8px; }
.stat-item .value { font-size: 26px; font-weight: 800; }
.green { color: #0a856a; }
.blue { color: #1890ff; }

.source-tag { 
  margin-top: 10px;
  padding: 6px 12px;
  border-radius: 6px;
  text-align: center;
  font-size: 12px;
  font-weight: bold;
  /* 基础玻璃感 */
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  border: 1px solid rgba(255, 255, 255, 0.2);
  display: inline-block;
  width: 100%;
  box-sizing: border-box;
 }

.is-cache { 
  background: rgba(82, 196, 26, 0.3) !important; 
  color: #b7eb8f !important;
  box-shadow: 0 2px 6px rgba(82, 196, 26, 0.2);
 }
.is-infer { 
  background: rgba(76, 207, 240, 0.3) !important; 
  color: #fff !important;
  box-shadow: 0 2px 6px rgba(76, 207, 240, 0.2);
 }

/* 表格样式对齐 */
.custom-table { background: transparent !important; }
:deep(.el-table tr) { background: transparent !important; }
:deep(.el-table th) { background: rgba(10, 133, 106, 0.05) !important; color: #333; }

/* 5. 黑暗模式与复选框适配 */
:deep(.el-checkbox__label) {
  color: var(--el-text-color-primary) !important;
}
.stats-content :deep(.el-checkbox__label) {
  color: #fff !important; /* Panel 内部始终保持白色 */
}
</style>