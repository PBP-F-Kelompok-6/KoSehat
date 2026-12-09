# Habit Tracker Mobile API

The mobile API uses the same `habit_tracker` models and database as the web application.
All endpoints are under `/habit-tracker/api/v1/` and return JSON.

## Authentication

The API uses Django session authentication. Flutter should:

1. Log in through `/auth/api/login/` and preserve the session cookie.
2. Call `/habit-tracker/api/v1/csrf/` and preserve the `csrftoken` cookie.
3. Send the cookie and `X-CSRFToken` header on every POST request.

Unauthenticated requests return JSON with HTTP 401/403 rather than an HTML login page.

## Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/habit-tracker/api/v1/csrf/` | Get CSRF token |
| GET | `/habit-tracker/api/v1/summary/` | Habit list and dashboard summary |
| GET | `/habit-tracker/api/v1/habits/?date=YYYY-MM-DD` | List habits and daily logs |
| POST | `/habit-tracker/api/v1/habits/` | Create a habit |
| POST | `/habit-tracker/api/v1/habits/<id>/toggle/` | Toggle completion |
| POST | `/habit-tracker/api/v1/habits/<id>/progress/` | Add progress |
| POST | `/habit-tracker/api/v1/habits/<id>/archive/` | Archive a habit |
| POST | `/habit-tracker/api/v1/hydration/` | Add hydration in ml |
| POST | `/habit-tracker/api/v1/sleep/` | Save sleep log |
| POST | `/habit-tracker/api/v1/focus/` | Save focus log |

All date query parameters use `YYYY-MM-DD`. Validation failures are JSON and use HTTP 400.

## Local and production settings

For local HTTP development, set `DJANGO_DEBUG=True`. The settings then use
non-secure `Lax` cookies. For PWS production, keep `DJANGO_DEBUG=False` and set
`DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` to the HTTPS deployment
values. Production cookies are secure and use `SameSite=None` for the Flutter
client.

