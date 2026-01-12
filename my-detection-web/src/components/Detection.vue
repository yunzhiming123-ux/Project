<script setup lang="ts">
import { ref, reactive, onMounted, onBeforeUnmount, nextTick, computed } from 'vue';
import axios from 'axios';
import { ElMessage, ElMessageBox } from 'element-plus';
import { UploadFilled, VideoPlay, Delete, Setting, ArrowLeft, FullScreen, VideoPause } from '@element-plus/icons-vue';

// --- 类型定义 ---
interface BBox {
  bbox: [number, number, number, number]; // [x1, y1, x2, y2]
  conf: number;
  class: string;
}

interface FrameData {
  [key: number]: BBox[];
}

// --- 响应式变量 ---
const rawVideoUrl = ref("");
const currentFileName = ref("");
const frameData = ref<FrameData>({});
const historyVideos = ref<string[]>([]);
const fps = ref(10);
const isPlaying = ref(false);
const currentTime = ref(0);
const duration = ref(0);
const uploadPercent = ref(0);
const isUploading = ref(false);
const confThreshold = ref(0.25);
const currentCount = ref(0);
const showStats = ref(true);

// DOM 引用
const videoPlayer = ref<HTMLVideoElement | null>(null);
const canvasOverlay = ref<HTMLCanvasElement | null>(null);
const container = ref<HTMLElement | null>(null);
const canvasStyle = reactive({ left: '0px', top: '0px', width: '0px', height: '0px' });

let animationId: number;

// --- 方法逻辑 ---

const refreshList = async () => {
  const res = await axios.get("http://localhost:8000/api/video/list");
  historyVideos.value = res.data;
};

const handleUploadProgress = (event: any) => {
  isUploading.value = true;
  uploadPercent.value = Math.round(event.percent);
};

const handleSuccess = (res: any) => {
  isUploading.value = false;
  refreshList();
  loadVideoData(res, "");
  ElMessage.success("分析完成");
};

const loadVideoData = (data: any, fileName: string) => {
  const result = data.frames ? data:(data.data || data);
  frameData.value = result.frames || [];
  fps.value = result.fps || 10;
  rawVideoUrl.value = fileName ? `http://localhost:8000/uploads/${fileName}` : result.videoUrl;
  
  nextTick(() => {
    if (videoPlayer.value) videoPlayer.value.load();
  });
};

const selectVideo = async (fileName: string) => {
  currentFileName.value = fileName;
  const res = await axios.post(`http://localhost:8000/api/video/process?fileName=${fileName}`);
  loadVideoData(res.data, fileName);
};

const confirmDelete = (name: string) => {
  ElMessageBox.confirm('确定物理删除该视频及分析缓存吗?', '警告', { type: 'warning' }).then(async () => {
    await axios.delete(`http://localhost:8000/api/video/${name}`);
    ElMessage.success('删除成功');
    if (currentFileName.value === name) {
      rawVideoUrl.value = "";
      frameData.value = {};
    }
    refreshList();
  });
};

// Canvas 绘制核心逻辑
const startDrawing = () => {
  const video = videoPlayer.value;
  const canvas = canvasOverlay.value;
  if (!video || !canvas) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const draw = () => {
    if (!isPlaying.value || video.paused) return;
    
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const idx = Math.floor(video.currentTime * fps.value);//实时计算当前视频时间戳对应的检测框索引
    const boxes = (frameData.value[idx] || []).filter(b => b.conf >= confThreshold.value);
    currentCount.value = boxes.length;

    if (video.videoWidth > 0) {
      const sx = canvas.width / video.videoWidth;
      const sy = canvas.height / video.videoHeight;
      
      boxes.forEach(item => {// 直接清除位图 boxes.forEach(item => { ctx.strokeRect(...); 
        const [x1, y1, x2, y2] = item.bbox;
        ctx.strokeStyle = '#00ff00';
        ctx.lineWidth = 2;
        ctx.strokeRect(x1 * sx, y1 * sy, (x2 - x1) * sx, (y2 - y1) * sy);
        
        ctx.fillStyle = '#00ff00';    
        
        ctx.font = "bold 12px Arial";
        ctx.fillText(`${item.class} ${Math.round(item.conf*100)}%`, x1 * sx, y1 * sy - 5);// 在位图层绘制矩形 ctx.fillText(...); // 在位图层绘制文字 });
      });
    }
    animationId = requestAnimationFrame(draw);// 这里实现了与浏览器刷新率（通常60fps）的同步
  };
  draw();
};

const syncCanvasSize = () => {
  const video = videoPlayer.value;
  const canvas = canvasOverlay.value;
  if (!video || !canvas) return;

  const rect = video.getBoundingClientRect();
  const videoRatio = video.videoWidth / video.videoHeight;
  const containerRatio = rect.width / rect.height;

  let actualW, actualH, left, top;
  if (containerRatio > videoRatio) {
    actualH = rect.height; actualW = actualH * videoRatio;
    left = (rect.width - actualW) / 2; top = 0;
  } else {
    actualW = rect.width; actualH = actualW / videoRatio;
    left = 0; top = (rect.height - actualH) / 2;
  }

  canvas.width = actualW;
  canvas.height = actualH;
  Object.assign(canvasStyle, {
    left: left + 'px',
    top: top + 'px',
    width: actualW + 'px',
    height: actualH + 'px'
  });
};

// 辅助函数
const formatTime = (sec: number) => {
  return `${Math.floor(sec/60)}:${Math.floor(sec%60).toString().padStart(2,'0')}`;
};

const togglePlay = () => {
  if (!videoPlayer.value) return;
  videoPlayer.value.paused ? videoPlayer.value.play() : videoPlayer.value.pause();
};

const toggleFullScreen = () => {
  if (!container.value) return;
  if (!document.fullscreenElement) {
    container.value.requestFullscreen();
  } else {
    document.exitFullscreen();
  }
  setTimeout(syncCanvasSize, 300);
};

// 生命周期
onMounted(() => {
  refreshList();
  window.addEventListener('resize', syncCanvasSize);
});

onBeforeUnmount(() => {
  window.removeEventListener('resize', syncCanvasSize);
  cancelAnimationFrame(animationId);
});

const onMetadataLoaded = () => {
  if (videoPlayer.value) {
    duration.value = videoPlayer.value.duration;
    syncCanvasSize(); // 视频加载完立即对齐 Canvas
  }
};
</script>

<template>
  <div class="app-container">
    <header class="header-section">
      <div class="upload-wrapper">
        <el-upload 
          drag 
          action="http://localhost:8000/api/video/upload" 
          :on-success="handleSuccess"
          :on-progress="handleUploadProgress"
          :show-file-list="false">
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div v-if="isUploading" class="upload-progress-overlay">
            <el-progress type="circle" :percentage="uploadPercent" :width="100"></el-progress>
            <p>正在分析视频...</p>
          </div>
          <div v-else class="el-upload__text">拖拽视频到此处或 <em>点击上传</em></div>
        </el-upload>
      </div>
    </header>

    <div class="main-content">
      <aside class="sidebar">
        <div class="sidebar-header">历史记录</div>
        <div class="video-list">
          <div 
            v-for="name in historyVideos" 
            :key="name" 
            class="video-item"
            :class="{ active: currentFileName === name }"
            @click="selectVideo(name)">
            <div class="video-item-content">
              <el-icon><VideoPlay /></el-icon>
              <span class="file-name">{{ name }}</span>
            </div>
            <el-button 
              type="primary" link
              @click.stop="confirmDelete(name)">
              <el-icon style="color: #000;"><Delete /></el-icon>
            </el-button>
          </div>
        </div>
      </aside>

      <main class="player-container">
        <div class="player-aspect-ratio" ref="container" @dblclick="toggleFullScreen">
          
          <div class="stats-panel-wrapper" :class="{ 'is-collapsed': !showStats }" v-if="rawVideoUrl">
            <div class="stats-content">
              <div class="stat-row">
                <el-tag size="small" effect="dark">FPS: {{ fps }}</el-tag>
                <el-tag size="small" type="success" effect="dark">目标: {{ currentCount }}</el-tag>
              </div>
              <div class="conf-slider">
                <span>置信度阈值: {{ confThreshold }}</span>
                <el-slider v-model="confThreshold" :min="0" :max="1" :step="0.05"></el-slider>
              </div>
            </div>
            <div class="toggle-btn" @click.stop="showStats = !showStats">
              <el-icon><Setting v-if="!showStats" /><ArrowLeft v-else /></el-icon>
            </div>
          </div>

          <video 
            ref="videoPlayer" 
            :src="rawVideoUrl" 
            @play="isPlaying = true; startDrawing()" 
            @pause="isPlaying = false"
            @timeupdate="currentTime = videoPlayer?.currentTime || 0"
            @loadedmetadata="onMetadataLoaded"
            @click="togglePlay"
            playsinline></video> 

          <canvas ref="canvasOverlay" :style="canvasStyle"></canvas>

          <div class="custom-controls" v-if="rawVideoUrl">
            <el-button type="primary" link @click="togglePlay">
               <el-icon v-if="!isPlaying"><VideoPlay /></el-icon>
               <el-icon v-else><VideoPause /></el-icon>
            </el-button>
            <div class="progress-wrapper">
                <el-slider v-model="currentTime" :max="duration" :step="0.01" @input="(v: number) => { if(videoPlayer) videoPlayer.currentTime = v }"></el-slider>
            </div>
            <span class="time-display">{{ formatTime(currentTime) }} / {{ formatTime(duration) }}</span>
            <el-button type="primary" link @click="toggleFullScreen">
              <el-icon><FullScreen /></el-icon>
            </el-button>
          </div>
        </div>
      </main>
    </div>
  </div>
</template>

<style scoped>

.app-container { display: flex; flex-direction: column; height: 100vh; background: #f0f2f5; }

.header-section { background: #fff; padding: 15px; border-bottom: 1px solid #ddd; display: flex; justify-content: center; align-items: center; }

.upload-wrapper { width: 400px; position: relative; }

.upload-progress-overlay { position: absolute; inset: 0; background: rgba(255,255,255,0.9); display: flex; flex-direction: column; align-items: center; justify-content: center; z-index: 10; }



.main-content { display: flex; flex: 1; overflow: hidden; }

.sidebar { width: 260px; background: #fff; border-right: 1px solid #ddd; }
.sidebar-header { border-radius: 10px; padding: 10px; background: #0a856a; }
.video-list { display: flex;flex-direction: column; /* 竖向排列 */margin: 5px;}
.video-item { display: flex; justify-content: space-between; padding: 10px; cursor: pointer; border-bottom: 1px solid #f0f0f0; transition: all 0.3s ease;}

.video-item:hover { /* 1. 玻璃质感：背景半透明并模糊背景内容 */
  background: rgba(255, 255, 255, 0.1); 
  backdrop-filter: blur(8px); 
  -webkit-backdrop-filter: blur(8px); /* 兼容 Safari */
  /* 2. 外阴影：柔和的扩散效果，取代生硬的黑边 */
  box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.3);

  /* 3. 玻璃高光边框：让边缘有光泽感 */
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 15px;
  /* 4. 轻微浮起感 */
  transform: translateY(-4px);
}

.video-item.active { border-radius: 15px; background: #0a856a; color: #fff; }



.player-container { flex: 1; background: #000; position: relative; overflow: hidden; }

.player-aspect-ratio { width: 100%; height: 100%; position: relative; display: flex; justify-content: center; align-items: center; }

video { width: 100%; height: 100%; object-fit: contain; z-index: 1; }

canvas { position: absolute; pointer-events: none; z-index: 10; }



/* 控制栏 */

.custom-controls {

  position: absolute; bottom: 0; width: 100%; height: 50px;

  background: linear-gradient(transparent, rgba(0,0,0,0.8));

  display: flex; align-items: center; padding: 0 20px;

  z-index: 15;

}

.progress-wrapper { flex: 1; margin: 0 15px; }

.time-display { color: #fff; font-size: 13px; min-width: 90px; }

.custom-controls .el-button { color: #fff; font-size: 20px; }



/* 参数面板 */

.stats-panel-wrapper {

  position: absolute;

  top: 60px;

  left: 0;

  z-index: 30;

  display: flex; align-items: flex-start;

  transition: transform 0.3s ease;

}

.is-collapsed { transform: translateX(-252px); }



.stats-content {

  width: 220px;

  padding: 15px;

  background: rgba(0, 0, 0, 0.37);

  color: white;

  border-radius: 0 0 8px  0;

  box-shadow: 2px 2px 10px rgba(0,0,0,0.5);

}



/* FPS 与 目标数同一行 */

.stat-row {

  display: flex;

  justify-content: space-between;

  align-items: center;

  gap: 8px;

  margin-bottom: 12px;

}

.stat-row .el-tag {

  flex: 1;

  text-align: center;

}



/* 阈值 slider */

.conf-slider span {

  font-size: 12px;

  color: #ccc;

  display: block;

  margin-bottom: 5px;

}



/* 侧边展开按钮 */

.toggle-btn {
  background: rgba(76, 207, 240, 0.562); 
  backdrop-filter: blur(8px); 
  -webkit-backdrop-filter: blur(8px); /* 兼容 Safari */
  width: 40px;

  height: 40px;

  display: flex; align-items: center; justify-content: center;


  cursor: pointer;

  border-radius: 0 8px 8px 0;

  box-shadow: 2px 0 8px rgba(0,0,0,0.3);

}

.toggle-btn i { color: #fff; font-size: 20px; }



/* --- 全屏修正 --- */

.player-aspect-ratio:fullscreen,

.player-aspect-ratio:-webkit-full-screen {

  background: #000;

}

.player-aspect-ratio:fullscreen .stats-panel-wrapper,

.player-aspect-ratio:-webkit-full-screen .stats-panel-wrapper {

  z-index: 2147483647 !important;

}

.player-aspect-ratio:fullscreen video { z-index: 1; }

.player-aspect-ratio:fullscreen canvas { z-index: 10; }

.player-aspect-ratio:fullscreen .custom-controls { z-index: 20; }

/* 1. 强制视频项内容文字为黑色 (针对普通状态) */
.video-item-content {
  color: #000000 !important;
}
</style>