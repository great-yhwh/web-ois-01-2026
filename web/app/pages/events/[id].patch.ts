export default defineEventHandler(async (event) => {
    const id = idParam(event, 'id')
    const body = await readBody(event)
    return relayApi(event, `/api/events/${id}`, { method: 'PATCH', body })
})