<template>
  <div class="page-shell">
    <el-card class="surface-card empty-card" shadow="never">
      <el-result
        icon="warning"
        title="暂无功能权限"
        sub-title="请联系管理员分配模块权限，或切换拥有访问权限的账号。"
      />
    </el-card>
  </div>
</template>

<style scoped>
.empty-card {
  min-height: 360px;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
