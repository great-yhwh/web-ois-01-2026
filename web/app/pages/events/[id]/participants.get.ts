type ApiParticipant = {
    user_id: number
    full_name: string
    email: string
    created_at: string
}

export default defineEventHandler(async (event) => {
    const id = idParam(event, 'id')

    const res = await callApi<ApiParticipant[]>(event, `/api/events/${id}/registrations`)

    if (res.status !== 200) {
        setResponseStatus(event, res.status)
        return res.data
    }

    // Безопасность: email участников не передается в браузер
    return (res.data || []).map(p => ({
        user_id: p.user_id,
        full_name: p.full_name,
        created_at: p.created_at,
    }))
})