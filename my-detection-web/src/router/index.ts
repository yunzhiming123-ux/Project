import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router';

const routes: Array<RouteRecordRaw> = [
  {
    path: '/',
    // 这是你的“壳子”组件，包含侧边栏、Header 和 RouterView
    component: () => import('@/components/TheWelcome.vue'),
    children: [
      {
        path: 'detection', // 对应路径为 /detection
        name: 'Detection',
        component: () => import('@/components/Detection.vue'),
        meta: { title: '视频分析中心' }
      },
      // {
      //   path: 'history', // 对应路径为 /history
      //   name: 'History',
      //   component: () => import('@/components/History.vue'),
      //   meta: { title: '历史统计' }
      // },
      // {
      //   path: "settings", // 对应路径为 /settings
      //   name: "Settings",
      //   component: () => import('@/components/Settings.vue'),
      //   meta: { title: "系统设置" }
      // }
    ]
  }
];

const router = createRouter({
  history: createWebHistory(),
  routes
});

// 路由守卫：动态修改网页标题
router.beforeEach((to) => {
  if (to.meta.title) {
    document.title = to.meta.title as string;
  }
});

export default router;