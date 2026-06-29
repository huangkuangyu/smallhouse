<template>
  <div class="flex h-screen">
    <!-- 侧边栏 -->
    <div class="w-64 bg-white shadow-md flex flex-col">
      <div class="p-6 border-b">
        <h2 class="text-xl font-bold text-primary flex items-center">
          <i class="fa fa-comments-o mr-2"></i>
          对话辅助系统
        </h2>
      </div>
      <nav class="flex-1 pt-4">
        <router-link 
          to="/" 
          class="flex items-center px-6 py-3 mb-1 text-gray-600 hover:bg-gray-50"
          :class="{ 'sidebar-item-active': $route.path === '/' }"
        >
          <i class="fa fa-home w-5 text-center mr-3"></i>
          <span>工作台</span>
        </router-link>
        <router-link 
          to="/history" 
          class="flex items-center px-6 py-3 mb-1 text-gray-600 hover:bg-gray-50"
          :class="{ 'sidebar-item-active': $route.path === '/history' }"
        >
          <i class="fa fa-history w-5 text-center mr-3"></i>
          <span>历史记录</span>
        </router-link>
        <router-link 
          to="/settings" 
          class="flex items-center px-6 py-3 mb-1 text-gray-600 hover:bg-gray-50"
          :class="{ 'sidebar-item-active': $route.path === '/settings' }"
        >
          <i class="fa fa-cog w-5 text-center mr-3"></i>
          <span>系统设置</span>
        </router-link>
      </nav>
    </div>

    <!-- 主内容区 -->
    <div class="flex-1 flex flex-col overflow-hidden">
      <router-view />
    </div>
  </div>
</template>

<script setup>
</script>
