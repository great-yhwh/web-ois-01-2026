<script setup lang="ts">
import type { Club, EventPage } from '~/types/api'

const route = useRoute()
const config = useRuntimeConfig()
const slug = computed(() => String(route.params.slug))

const { data: club, error: clubError } = await useFetch<Club>(() => `/api/clubs/slug/${slug.value}`)

if (clubError.value || !club.value) {
  const notFound = clubError.value?.status === 404 || clubError.value?.status === 422
  throw createError({
    status: notFound ? 404 : 502,
    statusText: notFound ? 'Not Found' : 'Bad Gateway',
    message: notFound ? 'Такого клуба нет' : 'Не удалось загрузить клуб',
    fatal: true,
  })
}

const { data: eventsData, error: eventsError } = await useFetch<EventPage>('/api/events', {
  query: { club_id: club.value.id, size: 100 },
})

if (eventsError.value) {
  throw createError({
    status: 502,
    statusText: 'Bad Gateway',
    message: 'Не удалось загрузить мероприятия клуба',
    fatal: true,
  })
}

const events = computed(() => eventsData.value?.items ?? [])

const title = computed(() => club.value?.name ?? 'Клуб')
const description = computed(() => club.value?.description || `Мероприятия клуба ${club.value?.name}`)

useSeoMeta({
  title,
  description,
  ogTitle: () => `${title.value} · WEB-ОИС`,
  ogDescription: description,
  ogImage: `${config.public.siteUrl}/og-default.png`,
  ogImageWidth: 1200,
  ogImageHeight: 630,
  ogUrl: () => `${config.public.siteUrl}/clubs/${slug.value}`,
  ogType: 'website',
  ogSiteName: 'WEB-ОИС',
  ogLocale: 'ru_RU',
  twitterCard: 'summary_large_image',
})
</script>

<template>
  <div v-if="club" class="club-page">
    <NuxtLink to="/" class="back">← Вся афиша</NuxtLink>

    <header style="margin: 1.5rem 0;">
      <h1>{{ club.name }}</h1>
      <p v-if="club.description" style="font-size: 1.125rem; color: #4b5563; margin-top: 0.5rem;">
        {{ club.description }}
      </p>
    </header>

    <section>
      <h2 style="margin-bottom: 1rem;">Мероприятия клуба</h2>
      <p v-if="!events.length" class="empty">У клуба пока нет мероприятий</p>
      <div v-else class="grid">
        <EventCard v-for="event in events" :key="event.id" :event="event" />
      </div>
    </section>
  </div>
</template>