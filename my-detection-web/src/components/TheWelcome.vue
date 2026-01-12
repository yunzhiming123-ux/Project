<template>
  <el-container class="layout-container">
    <el-aside class="layout-aside" :width="isCollapsed ? '64px' : '220px'">
      <el-menu 
        :default-active="route.path" 
        router 
        :collapse="isCollapsed" 
        class="glass-menu">

        <div class="aside-header">
          <span v-if="!isCollapsed" class="system-title">VISDRONE 实验室</span>
          <el-button type="primary" link @click="isCollapsed = !isCollapsed" class="collapse-btn">
            <el-icon><component :is="isCollapsed ? Expand : Fold" /></el-icon>
          </el-button>
        </div>

        <el-menu-item index="/detection">
          <el-icon><VideoCamera /></el-icon>
          <template #title style="color: black;">视频分析中心</template>
        </el-menu-item>

        <el-menu-item index="/history">
          <el-icon><Files /></el-icon>
          <template #title style="color: black;">检测历史统计</template>
        </el-menu-item>

        <el-menu-item index="/comparison">
          <el-icon><Tools /></el-icon>
          <template #title style="color: black;" >对比实验</template>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container class="main-container" :style="{ marginLeft: isCollapsed ? '64px' : '220px' }">
      <el-header class="layout-header">
        <div class="header-left">
          <el-switch 
            v-model="isDark" 
            inline-prompt 
            active-text="暗" 
            inactive-text="明" 
            @change="toggleDark" 
          />
        </div>

        <div class="header-right">
          <el-dropdown trigger="click">
            <span class="user-info">
              <el-avatar :size="32" src="https://cube.elemecdn.com/3/7c/3ea6beec64369c2642b92c6726f1epng.png" />
              <span v-if="!isCollapsed" class="user-name">管理员</span>
            </span>
            <template #dropdown>
              <el-dropdown-menu class="glass-dropdown">
                <el-dropdown-item>系统说明</el-dropdown-item>
                <el-dropdown-item divided @click="handleLogout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <el-main class="layout-main">
        <RouterView />
      </el-main>

      <el-footer class="layout-footer">© 智能目标检测系统 (YOLOv8) 2026</el-footer>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { useRoute } from 'vue-router';
import { Expand, Fold, VideoCamera, Files, Tools } from '@element-plus/icons-vue';
import { useDark, useToggle } from '@vueuse/core';

const isDark = useDark(); 
const toggleDark = useToggle(isDark);
const isCollapsed = ref(false);
const route = useRoute();

const handleLogout = () => {
  console.log('Logout logic here');
};
</script>

<style scoped>
/* 1. 整体容器 */
.layout-container { height: 100vh; width:100vw; background: #f0f2f5; display: flex;}

/* 2. 侧边栏：采用深翠绿风格 */
.layout-aside {
  background: linear-gradient(rgba(32, 192, 255, 0.5),rgba(61, 252, 141, 0.5)) ; /* 深色底 */
  transition: width 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
  position: fixed;
  height: 100%;
  left: 0;
  top: 0;
  z-index: 1001;
  box-shadow: 4px 0 15px rgba(0,0,0,0.1);
}

.aside-header {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 15px;
  color: white;
  border-bottom: 1px solid rgba(255,255,255,0.05);
}

.system-title { font-weight: bold; font-size: 16px; color: #0a856a; }

/* 3. 菜单样式：玻璃质感集成 */
.glass-menu {
  border-right: none;
  background: transparent !important;
}

/* 覆盖 Element 默认文字颜色 */
:deep(.el-menu-item) {
  color: rgba(7, 7, 7, 0.7) !important;
  margin: 8px 10px;
  border-radius: 12px;
  height: 50px;
  line-height: 50px;
  transition: all 0.3s ease;
}

/* 菜单悬停：玻璃蒙版效果 */
:deep(.el-menu-item:hover) {
  background: rgba(255, 255, 255, 0.1) !important;
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
  color: #fff !important;
  transform: translateX(4px);
}

/* 选中状态：你的深翠绿风格 */
:deep(.el-menu-item.is-active) {
  background: #0a856a !important;
  color: #fff !important;
  box-shadow: 0 4px 12px rgba(10, 133, 106, 0.3);
}

/* 4. 头部：毛玻璃蒙版 */
.layout-header {
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border-bottom: 1px solid rgba(0, 0, 0, 0.05);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  height: 60px;
  position: sticky;
  top: 0;
  z-index: 1000;
}

.main-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  transition: margin-left 0.3s;
}

.layout-main {
  background: #f0f2f5;
  padding: 20px;
}

/* 5. 页脚 */
.layout-footer {
  text-align: center;
  line-height: 60px;
  color: #999;
  font-size: 12px;
  background: rgba(255, 255, 255, 0.5);
  backdrop-filter: blur(5px);
}

.user-info { display: flex; align-items: center; cursor: pointer; gap: 10px; color: #333; }
.user-name { font-size: 14px; font-weight: 500; }

/* 隐藏侧边栏后的 Logo 样式 */
.el-menu--collapse {
  width: 64px;
}
</style>