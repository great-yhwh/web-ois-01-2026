export default defineEventHandler(async (event) => {
    const body = await readBody(event)

    const regRes = await callApi(event, '/api/auth/register', {
        method: 'POST',
        body: {
            email: body.email,
            full_name: body.full_name,
            password: body.password,
        },
    })

    if (regRes.status !== 201) {
        setResponseStatus(event, regRes.status)
        return regRes.data
    }

    const loginRes = await callApi(event, '/api/auth/login', {
        method: 'POST',
        body: {
            email: body.email,
            password: body.password,
        },
    })

    setResponseStatus(event, loginRes.status)
    return loginRes.data
})