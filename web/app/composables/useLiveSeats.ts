import { computed, unref, type MaybeRefOrGetter } from 'vue'
import type { EventItem } from '~/types/api'

export const useLiveSeats = () => useState<Record<number, number>>('live-seats', () => ({}))
export const useLiveEventStatus = () => useState<Record<number, string>>('live-event-status', () => ({}))
export const useLiveConnectionStatus = () => useState<'connected' | 'connecting'>('live-connection-status', () => 'connecting')

export function useFreeSeats(event: MaybeRefOrGetter<Pick<EventItem, 'id' | 'free_seats'>>) {
    const live = useLiveSeats()
    return computed(() => {
        const resolved = typeof event === 'function' ? (event as () => Pick<EventItem, 'id' | 'free_seats'>)() : unref(event)
        if (!resolved) return 0
        return live.value[resolved.id] ?? resolved.free_seats
    })
}