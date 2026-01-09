<template>
  <el-container class="layout-container">
    <el-aside class="layout-aside" :width="isCollapsed ? '64px' : '220px'">
      <el-menu 
        :default-active="route.path" 
        router 
        background-color="#2f3b52" 
        text-color="#fff"
        active-text-color="#ffd04b" 
        :collapse="isCollapsed" 
        class="el-menu-vertical-demo">

        <div class="aside-header">
          <span v-if="!isCollapsed" class="system-title">AI检测系统</span>
          <el-button type="text" @click="isCollapsed = !isCollapsed" class="collapse-btn">
            <el-icon><component :is="isCollapsed ? Expand : Fold" /></el-icon>
          </el-button>
        </div>

        <el-menu-item index="/detection">
          <el-icon><VideoCamera /></el-icon>
          <template #title>视频分析中心</template>
        </el-menu-item>

        <el-menu-item index="/history">
          <el-icon><Files /></el-icon>
          <template #title>检测历史统计</template>
        </el-menu-item>

        <el-menu-item index="/comparison">
          <el-icon><Tools /></el-icon>
          <template #title>系统设置</template>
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
              <el-dropdown-menu>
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
import { 
  Expand, Fold, VideoCamera, Files, Tools, Sunny, Moon 
} from '@element-plus/icons-vue';


import { useDark, useToggle } from '@vueuse/core';

// 1. 这一行代码会自动管理本地存储和 HTML 的 class
const isDark = useDark(); 

// 2. 这一行代码提供一个切换开关的函数
const toggleDark = useToggle(isDark);

const isCollapsed = ref(false);

const route = useRoute();

const handleLogout = () => {
  console.log('Logout logic here');
};
</script>

<style scoped>
.layout-container { height: 100vh; display: flex; }
.layout-aside {
  background-color: #2f3b52;
  transition: width 0.3s;
  position: fixed;
  height: 100%;
  left: 0;
  top: 0;
  z-index: 1001;
}
.aside-header {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: space-around;
  padding: 0 10px;
  color: white;
}
.system-title { font-weight: bold; font-size: 16px; white-space: nowrap; }
.main-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  transition: margin-left 0.3s;
}
.layout-header {
  background: #fff;
  border-bottom: 1px solid #e6e6e6;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  height: 60px;
}
.user-info { display: flex; align-items: center; cursor: pointer; gap: 10px; }
.layout-footer {
  text-align: center;
  line-height: 60px;
  color: #999;
  font-size: 12px;
  background: #fdfdfd;
}
.el-menu-vertical-demo:not(.el-menu--collapse) { width: 220px; border-right: none; }
</style>