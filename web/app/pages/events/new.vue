<script setup lang="ts">
import type { EventItem } from '~/types/api'
import EventForm from "../../components/EventForm.vue";

definePageMeta({ middleware: 'organizer' })
useSeoMeta({ title: 'Новое мероприятие', robots: 'noindex' })

const error = ref('')
const pending = ref(false)

async function create(payload: Record<string, unknown>) {
  error.value = ''
  pending.value = true
  try {
    const created = await $fetch<EventItem>('/bff/events', {
      method: 'POST',
      body: payload,
    })
    await navigateTo(`/events/${created.id}`)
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
  <EventForm
      title="Новое мероприятие"
      submit-label="Создать"
      loading-label="Создаём…"
      :pending="pending"
      :error="error"
      @submit="create"
  />
</template>