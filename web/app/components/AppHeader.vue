<script setup lang="ts">
const user = useUser()
const connectionStatus = useLiveConnectionStatus()

async function logout() {
  await $fetch('/bff/logout', { method: 'POST' }).catch(() => {})
  user.value = null
  await navigateTo('/')
}
</script>

<template>
  <header class="header">
    <div class="container header__inner">
      <div style="display: flex; align-items: center; gap: 0.75rem;">
        <NuxtLink to="/" class="header__logo">WEB-ОИС</NuxtLink>
        <span class="header__tagline">студенческая афиша</span>
        <span
            class="header__indicator"
            :class="{ 'header__indicator--connected': connectionStatus === 'connected' }"
            :title="connectionStatus === 'connected' ? 'Подключено к потоку' : 'Переподключение…'"
        >
          {{ connectionStatus === 'connected' ? '● на связи' : '○ переподключаемся…' }}
        </span>
      </div>

      <nav class="header__nav">
        <template v-if="user">
          <NuxtLink v-if="user.role !== 'student'" to="/events/new">Создать</NuxtLink>
          <NuxtLink to="/me">Мои записи</NuxtLink>
          <span class="header__user">{{ user.full_name }}</span>
          <button class="header__logout" @click="logout">Выйти</button>
        </template>
        <NuxtLink v-else to="/login">Войти</NuxtLink>
      </nav>
    </div>
  </header>
</template>

<style scoped>
.header__indicator {
  font-size: 0.8125rem;
  color: #9ca3af;
  user-select: none;
  transition: color 0.2s ease;
  margin-left: 0.5rem;
}

.header__indicator--connected {
  color: #10b981;
}
</style>