<!--
 * @Author: suziping123 3268845120@qq.com
 * @Date: 2026-01-09 16:25:08
 * @LastEditors: suziping123 3268845120@qq.com
 * @LastEditTime: 2026-01-09 22:08:55
 * @FilePath: \Project\my-detection-web\src\components\History.vue
 * @Description: 这是默认设置,请设置`customMade`, 打开koroFileHeader查看配置 进行设置: https://github.com/OBKoro1/koro1FileHeader/wiki/%E9%85%8D%E7%BD%AE
-->
<template>
  <div class="history-container">
    <h2>检测历史统计</h2>
    <el-card>
      <el-table :data="historyData" style="width: 100%" v-loading="loading">
        <el-table-column prop="fileName" label="视频名称" min-width="180" />
        <el-table-column prop="duration" label="时长" width="100" />
        <el-table-column prop="totalObjects" label="检出目标总数" width="120" />
        <el-table-column label="主要类别" min-width="200">
          <template #default="scope">
            <el-tag v-for="[cls, count] in scope.row.topCategories" :key="cls" size="small" style="margin-right: 5px">
              {{ cls }}: {{ count }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150">
          <template #default="scope">
            <el-button size="small" type="primary" @click="viewDetail(scope.row)">回看</el-button>
            <el-button size="small" type="danger" @click="handleDelete(scope.row.fileName)">删除</el-button>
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

const historyData = ref([]);
const loading = ref(false);
const router = useRouter();

const fetchHistory = async () => {
  loading.ref = true;
  try {
    const res = await axios.get('http://localhost:8000/api/video/history');
    historyData.value = res.data;
  } catch (err) {
    ElMessage.error('获取历史记录失败');
  } finally {
    loading.value = false;
  }
};

const viewDetail = (row) => {
  // 跳转回检测页面并自动加载该视频
  router.push({ path: '/detection', query: { file: row.fileName } });
};

const handleDelete = async (fileName) => {
  await ElMessageBox.confirm('确定要彻底删除该记录及视频吗？', '警告', { type: 'warning' });
  try {
    await axios.delete(`http://localhost:8000/api/video/${fileName}`);
    ElMessage.success('删除成功');
    fetchHistory(); // 刷新列表
  } catch (err) {
    ElMessage.error('删除失败');
  }
};

onMounted(fetchHistory);
</script>

<style scoped>

</style>