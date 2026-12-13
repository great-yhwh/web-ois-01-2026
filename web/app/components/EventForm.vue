<script setup lang="ts">
import type { Club, EventItem, Room } from '~/types/api'
import { toTomskDateInput, toTomskTimeInput } from '~/utils/format'

const props = defineProps<{
  initial?: EventItem | null
  title: string
  submitLabel?: string
  loadingLabel?: string
  pending?: boolean
  error?: string
}>()

const emit = defineEmits<{
  submit: [payload: {
    title: string
    description: string
    club_id: number | null
    room_id: number | null
    starts_at: string
    ends_at: string
    capacity: number
  }]
}>()

const { data: options } = await useFetch<{ clubs: Club[], rooms: Room[] }>('/bff/event-form')

const onlyClub = options.value?.clubs.length === 1 ? options.value.clubs[0]!.id : null

const form = reactive({
  title: props.initial?.title ?? '',
  description: props.initial?.description ?? '',
  club_id: props.initial?.club_id ?? onlyClub,
  room_id: props.initial?.room_id ?? null,
  date: props.initial?.starts_at ? toTomskDateInput(props.initial.starts_at) : '',
  start: props.initial?.starts_at ? toTomskTimeInput(props.initial.starts_at) : '18:00',
  end: props.initial?.ends_at ? toTomskTimeInput(props.initial.ends_at) : '20:00',
  capacity: props.initial?.capacity ?? 30,
})

const room = computed(() => options.value?.rooms.find(r => r.id === form.room_id))

const tomsk = (date: string, time: string) => `${date}T${time}:00+07:00`

function handleSubmit() {
  emit('submit', {
    title: form.title,
    description: form.description,
    club_id: form.club_id,
    room_id: form.room_id,
    starts_at: tomsk(form.date, form.start),
    ends_at: tomsk(form.date, form.end),
    capacity: form.capacity,
  })
}
</script>

<template>
  <form class="form form--wide" @submit.prevent="handleSubmit">
    <h1>{{ title }}</h1>

    <label class="field">
      <span>Название</span>
      <input v-model.trim="form.title" required minlength="3" maxlength="200">
    </label>

    <label class="field">
      <span>Описание</span>
      <textarea v-model.trim="form.description" rows="4" maxlength="5000" />
    </label>

    <div class="form__row">
      <label class="field">
        <span>Клуб</span>
        <select v-model.number="form.club_id" required>
          <option :value="null" disabled>Выберите клуб</option>
          <option v-for="club in options?.clubs" :key="club.id" :value="club.id">{{ club.name }}</option>
        </select>
      </label>
      <label class="field">
        <span>Аудитория</span>
        <select v-model.number="form.room_id" required>
          <option :value="null" disabled>Выберите аудиторию</option>
          <option v-for="r in options?.rooms" :key="r.id" :value="r.id">{{ r.name }} — до {{ r.capacity }} мест</option>
        </select>
      </label>
    </div>

    <div class="form__row">
      <label class="field">
        <span>Дата</span>
        <input v-model="form.date" type="date" required>
      </label>
      <label class="field">
        <span>Начало</span>
        <input v-model="form.start" type="time" required>
      </label>
      <label class="field">
        <span>Конец</span>
        <input v-model="form.end" type="time" required>
      </label>
      <label class="field">
        <span>Мест</span>
        <input v-model.number="form.capacity" type="number" required min="1" :max="room?.capacity ?? 1000">
      </label>
    </div>

    <p class="form__hint">Время — по Томску. Мероприятие проходит модерацию.</p>
    <p v-if="error" class="form__error" role="alert">{{ error }}</p>
    <button class="button" :disabled="pending">
      {{ pending ? (loadingLabel ?? 'Сохраняем…') : (submitLabel ?? 'Сохранить') }}
    </button>
  </form>
</template>