<script setup lang="ts">
import type { EventItem } from '~/types/api'

type Participant = {
  user_id: number
  full_name: string
  created_at: string
}

const route = useRoute()
const config = useRuntimeConfig()
const user = useUser()

const { data: event, error, refresh } = await useFetch<EventItem>(() => `/api/events/${route.params.id}`)

if (error.value) {
  const notFound = error.value.status === 404 || error.value.status === 422
  throw createError({
    status: notFound ? 404 : 502,
    statusText: notFound ? 'Not Found' : 'Bad Gateway',
    message: notFound ? 'Такого мероприятия нет' : 'Не удалось загрузить мероприятие',
    fatal: true,
  })
}

const canManage = computed(() => {
  if (!user.value || !event.value) return false
  if (user.value.role === 'admin') return true
  if (user.value.role === 'organizer') {
    return user.value.clubs?.some(c => c.id === event.value?.club_id) ?? false
  }
  return false
})

const { data: participants, status: participantsStatus } = await useFetch<Participant[]>(
    () => `/bff/events/${route.params.id}/participants`,
    {
      server: false,
      immediate: !!canManage.value,
    },
)

const when = computed(() =>
    event.value ? `${formatDate(event.value.starts_at)}, ${formatTimeRange(event.value.starts_at, event.value.ends_at)}` : '',
)

const description = computed(() =>
    event.value ? `${when.value}, ${event.value.room?.name}. ${event.value.description}` : '',
)

useSeoMeta({
  title: () => event.value?.title,
  description,
  ogTitle: () => event.value?.title,
  ogDescription: description,
  ogImage: `${config.public.siteUrl}/og-default.png`,
  ogImageWidth: 1200,
  ogImageHeight: 630,
  ogUrl: () => `${config.public.siteUrl}/events/${route.params.id}`,
  ogType: 'website',
  ogSiteName: 'WEB-ОИС',
  ogLocale: 'ru_RU',
  twitterCard: 'summary_large_image',
})
</script>

<template>
  <article v-if="event" class="event">
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem;">
      <NuxtLink to="/" class="back">← Вся афиша</NuxtLink>
      <NuxtLink
          v-if="canManage"
          :to="`/events/${event.id}/edit`"
          class="button button--ghost"
      >
        Изменить
      </NuxtLink>
    </div>

    <p class="card__club">{{ event.club?.name }}</p>
    <h1>{{ event.title }}</h1>

    <dl class="facts">
      <dt>Когда</dt>
      <dd>{{ when }}</dd>
      <dt>Где</dt>
      <dd>{{ event.room?.name }}, {{ event.room?.building }}</dd>
      <dt>Места</dt>
      <dd class="seats" :class="{ 'seats--none': event.free_seats <= 0 }">
        {{ seatsLabel(event.free_seats) }} из {{ event.capacity }}
      </dd>
    </dl>

    <p class="event__description">{{ event.description }}</p>

    <RegisterButton v-if="event.status === 'published'" :event="event" @changed="refresh()" />

    <section v-if="canManage" style="margin-top: 2.5rem; border-top: 1px solid #e5e7eb; padding-top: 1.5rem;">
      <h2>Участники ({{ participants?.length ?? 0 }})</h2>
      <p v-if="participantsStatus === 'pending'" class="form__hint">Загружаем список…</p>
      <p v-else-if="!participants?.length" class="empty">Пока никто не записался</p>
      <ul
          v-else
          style="list-style: none; padding: 0; margin-top: 1rem; display: flex; flex-direction: column; gap: 0.5rem;"
      >
        <li
            v-for="p in participants"
            :key="p.user_id"
            style="display: flex; justify-content: space-between; padding: 0.5rem 0; border-bottom: 1px solid #f3f4f6;"
        >
          <span style="font-weight: 500;">{{ p.full_name }}</span>
          <span style="color: #6b7280; font-size: 0.875rem;">{{ formatDateTime(p.created_at) }}</span>
        </li>
      </ul>
    </section>
  </article>
</template>