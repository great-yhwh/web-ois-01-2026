<script setup lang="ts">
import type { Club, EventPage } from '~/types/api'

const PAGE_SIZE = 6

const route = useRoute()
const config = useRuntimeConfig()

const clubId = computed(() => Number(route.query.club) || undefined)
const days = computed(() => (route.query.days === '7' ? 7 : undefined))
const page = computed(() => Math.max(1, Number(route.query.page) || 1))

function getTomskDate(date: Date): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Tomsk' }).format(date)
}

const dateRange = computed(() => {
  if (days.value === 7) {
    const now = new Date()
    const date_from = getTomskDate(now)
    const future = new Date(now.getTime() + 7 * 24 * 60 * 60 * 1000)
    const date_to = getTomskDate(future)
    return { date_from, date_to }
  }
  return { date_from: undefined, date_to: undefined }
})

const { data: clubs } = await useFetch<Club[]>('/api/clubs')

const { data: afisha, error } = await useFetch<EventPage>('/api/events', {
  query: {
    club_id: clubId,
    date_from: computed(() => dateRange.value.date_from),
    date_to: computed(() => dateRange.value.date_to),
    page,
    size: PAGE_SIZE,
  },
})

if (error.value) {
  throw createError({ status: 502, statusText: 'Bad Gateway', message: 'Не удалось загрузить афишу', fatal: true })
}

const pages = computed(() => Math.ceil((afisha.value?.total ?? 0) / PAGE_SIZE))

function afishaLink(club?: number, toDays?: number, toPage = 1) {
  const query: Record<string, string> = {}
  if (club) query.club = String(club)
  if (toDays) query.days = String(toDays)
  if (toPage > 1) query.page = String(toPage)
  return { path: '/', query }
}

const description = 'Лекции, турниры, кино и мастер-классы студенческих клубов. Записаться можно онлайн.'
useSeoMeta({
  title: 'Афиша',
  description,
  ogTitle: 'Афиша студенческих клубов · WEB-ОИС',
  ogDescription: description,
  ogImage: `${config.public.siteUrl}/og-default.png`,
  ogUrl: config.public.siteUrl,
  ogType: 'website',
  ogLocale: 'ru_RU',
  twitterCard: 'summary_large_image',
})
</script>

<template>
  <div>
    <h1>Афиша</h1>

    <div style="display: flex; flex-direction: column; gap: 0.75rem; margin-bottom: 1.5rem;">
      <nav class="filters" aria-label="Даты">
        <NuxtLink
            :to="afishaLink(clubId, undefined)"
            class="chip"
            :class="{ 'chip--active': !days }"
        >
          Все даты
        </NuxtLink>
        <NuxtLink
            :to="afishaLink(clubId, 7)"
            class="chip"
            :class="{ 'chip--active': days === 7 }"
        >
          Ближайшие 7 дней
        </NuxtLink>
      </nav>

      <nav class="filters" aria-label="Клубы">
        <NuxtLink
            :to="afishaLink(undefined, days)"
            class="chip"
            :class="{ 'chip--active': !clubId }"
        >
          Все
        </NuxtLink>
        <NuxtLink
            v-for="club in clubs"
            :key="club.id"
            :to="afishaLink(club.id, days)"
            class="chip"
            :class="{ 'chip--active': club.id === clubId }"
        >
          {{ club.name }}
        </NuxtLink>
      </nav>
    </div>

    <p v-if="!afisha?.items.length" class="empty">Здесь пока пусто — загляните позже.</p>

    <div v-else class="grid">
      <EventCard v-for="event in afisha.items" :key="event.id" :event="event" />
    </div>

    <nav v-if="pages > 1" class="pager" aria-label="Страницы">
      <NuxtLink v-if="page > 1" :to="afishaLink(clubId, days, page - 1)">← Раньше</NuxtLink>
      <span>Страница {{ page }} из {{ pages }}</span>
      <NuxtLink v-if="page < pages" :to="afishaLink(clubId, days, page + 1)">Позже →</NuxtLink>
    </nav>
  </div>
</template>
