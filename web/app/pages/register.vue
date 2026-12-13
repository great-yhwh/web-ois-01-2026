<script setup lang="ts">
import type { User } from '~/types/api'

const route = useRoute()
const user = useUser()

const fullName = ref('')
const email = ref('')
const password = ref('')

const fieldErrors = reactive({
  full_name: '',
  email: '',
  password: '',
})
const generalError = ref('')
const pending = ref(false)

const next = computed(() => {
  const value = String(route.query.next ?? '/')
  return value.startsWith('/') && !value.startsWith('//') && !value.startsWith('/\\') ? value : '/'
})

function clearErrors() {
  fieldErrors.full_name = ''
  fieldErrors.email = ''
  fieldErrors.password = ''
  generalError.value = ''
}

async function submit() {
  clearErrors()
  pending.value = true

  try {
    const loggedInUser = await $fetch<User>('/bff/register', {
      method: 'POST',
      body: {
        full_name: fullName.value,
        email: email.value,
        password: password.value,
      },
    })
    user.value = loggedInUser
    await navigateTo(next.value)
  }
  catch (e: any) {
    const status = e.status || e.statusCode || e.response?.status
    const data = e.data || e.response?._data

    if (status === 409) {
      fieldErrors.email = 'Этот email уже зарегистрирован'
    }
    else if (status === 422 && Array.isArray(data?.detail)) {
      for (const item of data.detail) {
        const loc = item.loc || []
        const field = String(loc[loc.length - 1])
        if (field === 'password') {
          fieldErrors.password = 'Пароль — не короче 15 символов'
        }
        else if (field === 'email') {
          fieldErrors.email = 'Проверьте адрес почты'
        }
        else if (field === 'full_name') {
          fieldErrors.full_name = 'Укажите корректное имя'
        }
        else {
          generalError.value = apiErrorMessage(e)
        }
      }
    }
    else {
      generalError.value = apiErrorMessage(e)
    }
  }
  finally {
    pending.value = false
  }
}

useSeoMeta({ title: 'Регистрация', robots: 'noindex' })
</script>

<template>
  <form class="form" @submit.prevent="submit">
    <h1>Регистрация</h1>

    <label class="field">
      <span>Имя и фамилия</span>
      <input
          v-model.trim="fullName"
          type="text"
          autocomplete="name"
          required
          minlength="2"
          maxlength="200"
      >
      <span v-if="fieldErrors.full_name" class="form__error" role="alert" style="margin-top: 0.25rem;">
        {{ fieldErrors.full_name }}
      </span>
    </label>

    <label class="field">
      <span>Email</span>
      <input
          v-model.trim="email"
          type="email"
          autocomplete="email"
          required
      >
      <span v-if="fieldErrors.email" class="form__error" role="alert" style="margin-top: 0.25rem;">
        {{ fieldErrors.email }}
      </span>
    </label>

    <label class="field">
      <span>Пароль</span>
      <input
          v-model="password"
          type="password"
          autocomplete="new-password"
          required
          minlength="15"
          maxlength="128"
      >
      <span v-if="fieldErrors.password" class="form__error" role="alert" style="margin-top: 0.25rem;">
        {{ fieldErrors.password }}
      </span>
    </label>

    <p v-if="generalError" class="form__error" role="alert">{{ generalError }}</p>

    <button class="button" :disabled="pending">
      {{ pending ? 'Регистрируем…' : 'Зарегистрироваться' }}
    </button>

    <p class="form__hint" style="margin-top: 1rem; text-align: center;">
      Уже есть аккаунт?
      <NuxtLink :to="{ path: '/login', query: route.query }">Войти</NuxtLink>
    </p>
  </form>
</template>