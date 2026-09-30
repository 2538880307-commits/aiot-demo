<template>
  <div class="login-page">
    <div class="login-glow glow-a"></div>
    <div class="login-glow glow-b"></div>

    <section class="login-showcase">
      <h1>轨道交通检修工具智能监测管理平台</h1>
    </section>

    <section class="login-panel">
      <div class="login-card">
        <div class="login-card-head">
          <div class="panel-kicker">系统登录</div>
          <h2>登录系统</h2>
        </div>

        <el-form ref="formRef" :model="form" :rules="rules" class="login-form" @submit.prevent="handleLogin">
          <el-form-item prop="username">
            <el-input
              v-model="form.username"
              size="large"
              placeholder="用户名"
              autocomplete="username"
              :prefix-icon="User"
            />
          </el-form-item>
          <el-form-item prop="password">
            <el-input
              v-model="form.password"
              type="password"
              size="large"
              placeholder="密码"
              show-password
              autocomplete="current-password"
              :prefix-icon="Lock"
            />
          </el-form-item>

          <el-button
            type="primary"
            size="large"
            :loading="loading"
            class="submit-btn"
            @click="handleLogin"
          >
            登录并进入控制台
          </el-button>
        </el-form>
      </div>
    </section>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'
import { setSession } from '../auth/session'
import { http } from '../api/http'

const router = useRouter()
const formRef = ref(null)
const loading = ref(false)

const form = reactive({
  username: '',
  password: ''
})

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

const handleLogin = async () => {
  if (!formRef.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    const { data } = await http.post('/api/v1/auth/login', {
      username: form.username,
      password: form.password
    })

    const session = {
      username: data.username,
      employeeNo: data.employee_no,
      displayName: data.display_name || data.name || data.username,
      role: data.role === 'admin' ? '管理员' : '员工',
      roleKey: data.role_key || data.role,
      position: data.position || '',
      permissions: data.permissions || [],
      loginAt: data.login_at
    }

    setSession(session)
    ElMessage.success(`欢迎，${session.displayName}`)
    router.replace('/')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '登录失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  position: relative;
  min-height: 100vh;
  overflow: hidden;
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(420px, 0.85fr);
  gap: 24px;
  align-items: stretch;
  padding: 28px;
  background:
    linear-gradient(rgba(6, 17, 30, 0.56), rgba(6, 17, 30, 0.5)),
    url('/images/metro-train.jpg') center/cover no-repeat;
}

.login-page::after {
  content: "";
  position: absolute;
  inset: 0;
  background:
    linear-gradient(transparent 94%, rgba(255, 255, 255, 0.05) 94%),
    linear-gradient(90deg, transparent 94%, rgba(255, 255, 255, 0.05) 94%);
  background-size: 28px 28px;
  opacity: 0.4;
  pointer-events: none;
}

.login-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(20px);
  pointer-events: none;
  animation: drift 10s ease-in-out infinite;
}

.glow-a {
  top: 8%;
  left: 10%;
  width: 260px;
  height: 260px;
  background: rgba(15, 143, 149, 0.34);
}

.glow-b {
  right: 18%;
  bottom: 8%;
  width: 220px;
  height: 220px;
  background: rgba(34, 197, 94, 0.18);
  animation-delay: -3s;
}

.login-showcase,
.login-panel {
  position: relative;
  z-index: 1;
}

.login-showcase {
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  padding: 26px 18px 26px 8px;
  color: #f4fbfd;
}

.showcase-badge {
  display: inline-flex;
  align-self: flex-start;
  padding: 9px 14px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.12);
  font-size: 12px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  backdrop-filter: blur(8px);
}

.login-showcase h1 {
  margin: 24px 0 16px;
  max-width: 760px;
  font-size: clamp(40px, 6vw, 68px);
  line-height: 1.04;
  letter-spacing: -0.03em;
}

.login-showcase p {
  margin: 0;
  max-width: 680px;
  color: rgba(244, 251, 253, 0.8);
  line-height: 1.85;
  font-size: 16px;
}

.showcase-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  margin-top: auto;
  padding-top: 34px;
}

.showcase-card {
  padding: 18px;
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.12);
  backdrop-filter: blur(12px);
  box-shadow: 0 16px 40px rgba(5, 18, 30, 0.16);
}

.showcase-card span {
  display: inline-flex;
  width: 34px;
  height: 34px;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.12);
  font-size: 12px;
  font-weight: 700;
}

.showcase-card strong {
  display: block;
  margin-top: 16px;
  font-size: 18px;
}

.showcase-card small {
  display: block;
  margin-top: 10px;
  color: rgba(244, 251, 253, 0.72);
  line-height: 1.7;
  font-size: 13px;
}

.login-panel {
  display: flex;
  align-items: center;
  justify-content: center;
}

.login-card {
  width: min(100%, 480px);
  padding: 34px;
  border-radius: 30px;
  border: 1px solid rgba(255, 255, 255, 0.42);
  background: rgba(245, 250, 251, 0.78);
  box-shadow: 0 30px 80px rgba(5, 18, 30, 0.28);
  backdrop-filter: blur(18px);
}

.panel-kicker {
  display: inline-flex;
  padding: 8px 12px;
  border-radius: 999px;
  background: rgba(15, 143, 149, 0.12);
  color: #0f4f68;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.login-card-head h2 {
  margin: 18px 0 10px;
  font-size: 38px;
  line-height: 1.08;
  color: #102033;
}

.login-card-head p {
  margin: 0 0 28px;
  color: #627489;
  line-height: 1.75;
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.submit-btn {
  width: 100%;
  height: 50px;
  margin-top: 8px;
}

.login-footnote {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 18px;
  color: #627489;
  font-size: 13px;
}

.status-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #17b26a;
  box-shadow: 0 0 0 6px rgba(23, 178, 106, 0.14);
}

@keyframes drift {
  0%,
  100% {
    transform: translate3d(0, 0, 0);
  }

  50% {
    transform: translate3d(0, -14px, 0);
  }
}

@media (max-width: 1180px) {
  .login-page {
    grid-template-columns: 1fr;
  }

  .showcase-grid {
    grid-template-columns: 1fr;
  }

  .login-panel {
    justify-content: flex-start;
  }
}

@media (max-width: 768px) {
  .login-page {
    padding: 16px;
    gap: 18px;
  }

  .login-showcase {
    padding: 8px 2px 0;
  }

  .login-showcase h1 {
    font-size: 34px;
  }

  .login-showcase p {
    font-size: 14px;
  }

  .login-card {
    padding: 24px 20px;
    border-radius: 24px;
  }

  .login-card-head h2 {
    font-size: 30px;
  }
}
</style>
