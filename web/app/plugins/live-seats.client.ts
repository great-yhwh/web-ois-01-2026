import type { SeatsUpdate } from '~/types/api'

export default defineNuxtPlugin(() => {
    const live = useLiveSeats()
    const liveStatus = useLiveEventStatus()
    const connectionStatus = useLiveConnectionStatus()

    onNuxtReady(() => {
        let source: EventSource | null = null
        let sleepTimeout: ReturnType<typeof setTimeout> | null = null

        function connect() {
            if (source) return
            connectionStatus.value = 'connecting'
            source = new EventSource('/api/live/seats')
            source.onopen = () => {
                connectionStatus.value = 'connected'
            }
            source.onerror = () => {
                connectionStatus.value = 'connecting'
            }
            source.addEventListener('snapshot', (message) => {
                const items: SeatsUpdate[] = JSON.parse(message.data)
                live.value = Object.fromEntries(items.map(item => [item.event_id, item.free_seats]))
                for (const item of items) {
                    if (item.status) {
                        liveStatus.value[item.event_id] = item.status
                    }
                }
            })
            source.addEventListener('seats', (message) => {
                const data: SeatsUpdate = JSON.parse(message.data)
                live.value[data.event_id] = data.free_seats
                if (data.status) {
                    liveStatus.value[data.event_id] = data.status
                }
            })
        }
        function disconnect() {
            if (source) {
                source.close()
                source = null
                connectionStatus.value = 'connecting'
            }
        }
        connect()
        document.addEventListener('visibilitychange', () => {
            if (document.visibilityState === 'hidden') {
                sleepTimeout = setTimeout(() => {
                    disconnect()
                }, 60 * 1000)
            }
            else if (document.visibilityState === 'visible') {
                if (sleepTimeout) {
                    clearTimeout(sleepTimeout)
                    sleepTimeout = null
                }
                if (!source) {
                    connect()
                }
            }
        })
    })
})