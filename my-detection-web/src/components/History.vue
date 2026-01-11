<template>
  <div class="history-container">
    <div class="header-banner">
      <h2 class="history-title">检测历史统计 <span>History Logs</span></h2>
      <el-button type="primary" class="refresh-btn" @click="fetchHistory" :loading="loading">
        同步云端数据
      </el-button>
    </div>

    <el-card class="glass-card" shadow="never">
      <el-table 
        :data="historyData" 
        style="width: 100%" 
        v-loading="loading"
        class="custom-table"
      >
        <el-table-column prop="fileName" label="视频名称" min-width="180" />
        <el-table-column prop="duration" label="时长" width="100">
          <template #default="scope">
            <span class="time-tag">{{ scope.row.duration }}s</span>
          </template>
        </el-table-column>
        <el-table-column prop="totalObjects" label="检出目标总数" width="120">
          <template #default="scope">
            <b style="color: #0a856a">{{ scope.row.totalObjects }}</b>
          </template>
        </el-table-column>
        <el-table-column label="主要类别" min-width="200">
          <template #default="scope">
            <el-tag 
              v-for="[cls, count] in scope.row.topCategories" 
              :key="cls" 
              class="category-tag"
            >
              {{ cls }}: {{ count }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="scope">
            <div class="ops-btns">
              <el-button size="small" class="view-btn" @click="viewDetail(scope.row)">回看</el-button>
              <el-button size="small" type="danger" link @click="handleDelete(scope.row.fileName)">删除</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue';
import axios from 'axios';
import { ElMessage, ElMessageBox } from 'element-plus';
import { useRouter } from 'vue-router';

// 注意：这里需要根据你后端返回的具体接口数据结构定义
interface HistoryItem {
  fileName: string;
  duration: number;
  totalObjects: number;
  topCategories: [string, number][];
}

const historyData = ref<HistoryItem[]>([]);
const loading = ref(false);
const router = useRouter();

const fetchHistory = async () => {
  loading.value = true; // 修正了你原代码中的 loading.ref 错误
  try {
    const res = await axios.get('http://localhost:8000/api/video/history');
    historyData.value = res.data;
  } catch (err) {
    ElMessage.error('获取历史记录失败');
  } finally {
    loading.value = false;
  }
};

const viewDetail = (row: HistoryItem) => {
  router.push({ path: '/detection', query: { file: row.fileName } });
};

const handleDelete = async (fileName: string) => {
  try {
    await ElMessageBox.confirm('确定要彻底删除该记录及视频吗？', '警告', { 
      type: 'warning',
      confirmButtonClass: 'danger-confirm-btn'
    });
    await axios.delete(`http://localhost:8000/api/video/${fileName}`);
    ElMessage.success('删除成功');
    fetchHistory();
  } catch (err) {
    if (err !== 'cancel') ElMessage.error('删除失败');
  }
};

onMounted(fetchHistory);
</script>

<style scoped>
/* 容器布局 */
.history-container {
  padding: 24px;
  min-height: calc(100vh - 120px);
  background: #f0f2f5;
}

/* 顶部标题栏 */
.header-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.history-title {
  margin: 0;
  color: #333;
  font-size: 24px;
  font-weight: 600;
}

.history-title span {
  font-size: 14px;
  color: #999;
  font-weight: normal;
  margin-left: 10px;
  text-transform: uppercase;
}

/* 玻璃质感卡片 */
.glass-card {
  border: 1px solid rgba(255, 255, 255, 0.3);
  background: rgba(255, 255, 255, 0.6) !important;
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-radius: 16px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.05);
}

/* 按钮风格对齐 */
.refresh-btn {
  background-color: #0a856a !important;
  border-color: #0a856a !important;
  border-radius: 8px;
}

.view-btn {
  background: #0a856a !important;
  color: white !important;
  border: none;
  transition: all 0.3s ease;
}

.view-btn:hover {
  opacity: 0.8;
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(10, 133, 106, 0.2);
}

/* 表格自定义样式 */
.custom-table {
  background: transparent !important;
}

:deep(.el-table) {
  --el-table-bg-color: transparent;
  --el-table-tr-bg-color: transparent;
  color: #000 !important; /* 强制内容为黑色 */
}

/* 黑暗模式适配：确保表格内的字还是黑的（根据你的特殊要求） */
.dark :deep(.el-table) {
  color: #000 !important;
}

:deep(.el-table th.el-table__cell) {
  background-color: rgba(10, 133, 106, 0.05) !important;
  color: #333;
  font-weight: bold;
}

/* 标签样式 */
.category-tag {
  background-color: rgba(10, 133, 106, 0.1);
  border: 1px solid rgba(10, 133, 106, 0.2);
  color: #0a856a;
  margin: 2px 4px;
  border-radius: 6px;
}

.time-tag {
  font-family: 'Courier New', Courier, monospace;
  color: #666;
}

.ops-btns {
  display: flex;
  gap: 12px;
  align-items: center;
}

/* 修正表格悬停背景色，使其不遮挡玻璃感 */
:deep(.el-table__row:hover > td) {
  background-color: rgba(255, 255, 255, 0.4) !important;
}
</style>