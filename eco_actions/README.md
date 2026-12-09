# Eco Actions API (Django REST Framework)

Base path: `/eco-actions/api/`. Tanggal berformat `YYYY-MM-DD` dan mengikuti zona waktu project. Semua check-in hanya dapat diakses pemiliknya.

## Autentikasi dan CSRF

Untuk Flutter Web lokal dengan backend PWS, jalankan Flutter dengan port tetap (misalnya `flutter run -d chrome --web-port=57093`). Pada environment PWS, tetapkan `KOSEHAT_EXTRA_CORS_ALLOWED_ORIGINS=http://localhost:57093` dan `KOSEHAT_EXTRA_CSRF_TRUSTED_ORIGINS=http://localhost:57093`, lalu restart layanan. Gunakan origin HTTPS frontend yang sebenarnya saat deployment; jangan memakai wildcard. Browser juga harus mengizinkan cookie lintas situs. Android menggunakan token dari `/auth/api/csrf/` dan Referer HTTPS same-origin.

Endpoint menggunakan DRF `SessionAuthentication` dan `IsAuthenticated`. Login Flutter menggunakan `POST /auth/api/login/`; sesi Django yang diterbitkan dipakai bersama oleh Eco Actions. Cookie `sessionid` harus dikirim pada setiap request. Untuk POST, PUT, PATCH, dan DELETE, kirim juga cookie `csrftoken` serta header `X-CSRFToken` dengan token terbaru setelah login. Jangan menonaktifkan CSRF pada Eco Actions.

Flutter Web pada port berbeda memerlukan konfigurasi CORS dan origin CSRF yang sesuai. Untuk pengujian lokal, origin tertentu dapat ditambahkan melalui environment `KOSEHAT_EXTRA_CSRF_TRUSTED_ORIGINS` (daftar dipisahkan koma); contohnya `http://127.0.0.1:57093`. Gunakan hostname frontend dan backend yang sama agar cookie CSRF dapat dibaca oleh browser. Untuk deployment, konfigurasikan origin terpercaya dan alur token sesuai domain aktual.

`pbp_django_auth` 0.4.0 hanya menyediakan GET dan POST; PUT dan DELETE memerlukan HTTP client yang memakai sesi dan token CSRF yang sama. Endpoint autentikasi dari modul kelompok saat ini memiliki `csrf_exempt` dan perlu ditinjau oleh pemilik autentikasi sebelum deployment.

Referensi: https://www.django-rest-framework.org/api-guide/authentication/#sessionauthentication dan https://pub.dev/documentation/pbp_django_auth/latest/pbp_django_auth/CookieRequest-class.html

## Endpoint

| Metode | URL | Fungsi |
| --- | --- | --- |
| GET | `check-ins/` | Riwayat; filter opsional `start_date`, `end_date` (inklusif), atau `week` (salah satu tanggal pada minggu Senin–Minggu) |
| POST | `check-ins/` | Membuat check-in |
| GET | `check-ins/<id>/` | Detail check-in |
| PUT | `check-ins/<id>/` | Mengganti semua field input |
| PATCH | `check-ins/<id>/` | Memperbarui sebagian field; hasil gabungan divalidasi |
| DELETE | `check-ins/<id>/` | Menghapus check-in |
| GET | `weekly-summary/?week=2026-12-01` | Ringkasan Senin–Minggu; tanpa parameter memakai minggu saat ini |

Jangan gunakan `week` bersamaan dengan `start_date`/`end_date`. Hari tanpa check-in memperoleh nol dalam `daily_points`.

## Contoh create

`POST /eco-actions/api/check-ins/` dengan `Content-Type: application/json`, cookie sesi dan cookie CSRF serta `X-CSRFToken`:

```json
{"date":"2026-12-01","reusable_bottle":true,"save_electricity":true,"went_shopping":true,"reusable_bag":false,"waste_categories":["organic","recyclable"]}
```

Respons 201 (waktu contoh):

```json
{"ok":true,"check_in":{"id":1,"date":"2026-12-01","reusable_bottle":true,"save_electricity":true,"went_shopping":true,"reusable_bag":false,"waste_categories":["organic","recyclable"],"total_points":30,"points_breakdown":{"reusable_bottle":10,"save_electricity":10,"reusable_bag":0,"waste_sorting":10},"created_at":"2026-12-01T10:00:00+07:00","updated_at":"2026-12-01T10:00:00+07:00"}}
```

Jika `went_shopping` false, `reusable_bag` harus null (boleh dihilangkan pada POST/PUT); jika true, wajib boolean. Kategori lain yang diperbolehkan adalah `residual`. `total_points`, `points_breakdown`, dan pengguna ditentukan server; masukan untuk poin diabaikan. `points_breakdown` tersedia di respons create, list, retrieve, dan update; jumlah komponennya sama dengan `total_points` untuk check-in yang disimpan melalui API. Waste Sorting bersifat opsional: kirim `waste_categories: []` jika tidak memilah sampah (0 poin); satu atau lebih kategori valid memperoleh 10 poin. Tanggal mendatang, kategori tidak valid/duplikat, serta tipe boolean yang tidak valid ditolak. Total harian dapat bernilai 0.

## Contoh ringkasan

Respons 200 untuk `GET weekly-summary/?week=2026-12-01`:

```json
{"ok":true,"week_start":"2026-11-30","week_end":"2026-12-06","total_points":30,"weekly_target":180,"target_reached":false,"check_in_count":1,"daily_points":[{"date":"2026-11-30","points":0},{"date":"2026-12-01","points":30},{"date":"2026-12-02","points":0},{"date":"2026-12-03","points":0},{"date":"2026-12-04","points":0},{"date":"2026-12-05","points":0},{"date":"2026-12-06","points":0}]}
```

## Status dan error

- `200`: GET, PUT, PATCH, atau DELETE berhasil; DELETE mengembalikan `{"ok":true,"message":"Check-in dihapus."}`.
- `201`: check-in berhasil dibuat.
- `400`: data, JSON, atau filter tidak valid. Contoh duplikasi tanggal:

  ```json
  {"ok":false,"code":"duplicate_check_in","message":"Check-in pada tanggal ini sudah ada.","existing_check_in_id":1,"errors":{"date":"Check-in pada tanggal ini sudah ada."}}
  ```

  `existing_check_in_id` adalah ID check-in milik pengguna yang sedang login dan dapat langsung digunakan untuk membuka detail atau edit. Format ini juga berlaku jika tanggal saat update berbenturan.

- `403`: belum login atau validasi CSRF gagal. DRF SessionAuthentication menggunakan 403 untuk keduanya; respons memiliki `ok: false` dan `message`.
- `404`: check-in tidak ditemukan atau milik pengguna lain.
- `405`: metode tidak didukung.
