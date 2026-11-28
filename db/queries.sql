-- Клубы и их афиша: каждый клуб и число его опубликованных мероприятий (включая клубы с 0, сортировка по убыванию)
SELECT
    c.name,
    count(e.id) AS published
FROM clubs c
         LEFT JOIN events e ON e.club_id = c.id AND e.status = 'published'
GROUP BY c.id, c.name
ORDER BY published DESC, c.name;

-- Организаторы: каждый организатор и клубы, которые он ведёт, одной строкой по алфавиту.
SELECT
    u.full_name,
    string_agg(c.name, ', ' ORDER BY c.name) AS clubs
FROM users u
         JOIN club_organizers co ON co.user_id = u.id
         JOIN clubs c ON c.id = co.club_id
GROUP BY u.id, u.full_name
ORDER BY u.full_name;

-- Активные студенты: пользователи, у которых две и больше активных записи, и число записей.
SELECT
    u.full_name,
    count(r.id) AS count
FROM users u
    JOIN registrations r ON r.user_id = u.id AND r.status = 'active'
GROUP BY u.id, u.full_name
HAVING count(r.id) >= 2
ORDER BY count DESC, u.full_name;

-- Загрузка аудиторий в ноябре: сколько часов аудитория занята мероприятиями на модерации и опубликованными
SELECT
    r.name,
    coalesce(round(sum(extract(epoch FROM (e.ends_at - e.starts_at)) / 3600.0), 2), 0.00) AS hours
FROM rooms r
         LEFT JOIN events e ON e.room_id = r.id
    AND e.status IN ('pending', 'published')
    AND e.starts_at >= '2026-11-01 00:00+07'
    AND e.starts_at < '2026-12-01 00:00+07'
GROUP BY r.id, r.name
ORDER BY hours DESC, r.name;

-- Мероприятия с тегом «IT» по времени начала.
SELECT
    e.title,
    e.starts_at
FROM events e
         JOIN event_tags et ON et.event_id = e.id
         JOIN tags t ON t.id = et.tag_id
WHERE t.name = 'IT'
ORDER BY e.starts_at;