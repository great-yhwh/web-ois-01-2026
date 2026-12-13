<script setup lang="ts">
import type { EventItem } from '~/types/api'

definePageMeta({ middleware: 'auth' })
useSeoMeta({ title: 'Редактирование мероприятия', robots: 'noindex' })

const route = useRoute()
const user = useUser()
const eventId = String(route.params.id)

const { data: event, error: fetchError } = await useFetch<EventItem>(() => `/api/events/${eventId}`)

if (fetchError.value || !event.value) {
  const notFound = fetchError.value?.status === 404 || fetchError.value?.status === 422
  throw createError({
    status: notFound ? 404 : 502,
    statusText: notFound ? 'Not Found' : 'Bad Gateway',
    message: notFound ? 'Такого мероприятия нет' : 'Не удалось загрузить мероприятие',
    fatal: true,
  })
}

// Проверка прав: только администратор или организатор клуба мероприятия (BR-8)
const canManage = computed(() => {
  if (!user.value || !event.value) return false
  if (user.value.role === 'admin') return true
  if (user.value.role === 'organizer') {
    return user.value.clubs?.some(c => c.id === event.value?.club_id) ?? false
  }
  return false
})

if (!canManage.value) {
  throw createError({
    status: 403,
    statusText: 'Forbidden',
    message: 'Редактировать мероприятие могут только организаторы клуба и администратор',
    fatal: true,
  })
}

const error = ref('')
const pending = ref(false)

async function update(payload: any) {
  error.value = ''
  pending.value = true
  try {
    await $fetch(`/bff/events/${eventId}`, {
      method: 'PATCH',
      body: payload,
    })
    await navigateTo(`/events/${eventId}`)
  }
  catch (e) {
    error.value = apiErrorMessage(e)
  }
  finally {
    pending.value = false
  }
}
</script>

<template>
  <div v-if="event">
    <EventForm
        title="Редактирование мероприятия"
        :initial="event"
        submit-label="Сохранить"
        loading-label="Сохраняем…"
        :pending="pending"
        :error="error"
        @submit="update"
    />
  </div>
</template>