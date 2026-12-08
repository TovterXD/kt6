# КТ‑6. Сервис заявок в поддержку

HelpDesk — учебный сервис заявок в поддержку для КТ‑6 «Деплой и итоговый проект». Пользователь регистрируется, отправляет заявку и получает подтверждение. Администратор видит общую очередь и меняет статус обращения. Веб-кабинет и Swagger доступны через один FastAPI-сервис.

## Локальный запуск на Windows

1. Запустите Docker Desktop и дождитесь запуска Docker Engine. Извлеките ZIP и откройте PowerShell в папке `HelpDesk`, где лежит `docker-compose.yml`.
2. Выполните команды:

   ```powershell
   docker compose up --build --wait --wait-timeout 120
   docker compose ps -a
   ```

3. Откройте [веб-кабинет](http://localhost:8765), [Swagger](http://localhost:8765/docs) и [проверку сервисов](http://localhost:8765/health). Сервис `migrate` должен завершиться с кодом 0 после применения миграций.
4. Создайте отдельного администратора. Введите пароль дважды в терминале. Минимум 10 символов.

   ```powershell
   docker compose exec api python -m app.cli create-admin --email admin@example.com --name "Администратор"
   ```

5. Зарегистрируйте обычного пользователя через сайт под другим email и отправьте заявку. Подтверждение появится во вкладке «Уведомления». Откройте сайт в приватном окне и войдите под администратором, чтобы сохранить обе сессии для демонстрации.

Остановка после работы — `docker compose down`. Данные PostgreSQL и Redis сохраняются в Docker volumes.

Если порт занят, задайте другой порт и соответствующий origin перед запуском. Например, в PowerShell:

```powershell
$env:APP_PORT = "8876"
$env:PUBLIC_ORIGIN = "http://localhost:8876"
docker compose up --build -d
```

## GitHub и проверка CI

Создайте на GitHub пустой репозиторий `kt6` без автоматического README. В PowerShell из папки проекта выполните команды. Подставьте имя своего аккаунта в URL.

```powershell
git init -b main
git add .
git commit -m "Add HelpDesk final project"
git remote add origin https://github.com/YOUR_USERNAME/kt6.git
git push -u origin main
```

Если Git попросит имя и email автора, задайте их через `git config user.name "Имя"` и `git config user.email "адрес@example.com"`, затем повторите commit. Файл `.env` исключён из Git.

После push откройте **Actions → Integration tests**. Workflow из `.github/workflows/ci.yml` собирает Docker-образ, запускает Compose, проверяет соответствие миграций моделям, создаёт тестового администратора и запускает восемь интеграционных тестов. При ошибке workflow выводит логи. Для приватного репозитория дайте преподавателю доступ перед сдачей.

## Публикация на VPS

Для КТ нужен работающий публичный URL. Один вариант — VPS с Docker Engine и Docker Compose v2, публичным IP и доменом или поддоменом. Можно использовать свой поддомен. Например, `kt6.example.com` здесь означает адрес, который вы замените своим. Укажите в DNS запись **A** с IPv4 VPS. Если есть рабочий IPv6, можно добавить **AAAA**. Откройте входящие TCP-порты **80** и **443** в правилах VPS и облачного провайдера.

На сервере клонируйте репозиторий. Для приватного проекта используйте авторизованный доступ GitHub или передайте распакованную папку на VPS через SCP/SFTP.

```bash
git clone https://github.com/YOUR_USERNAME/kt6.git
cd kt6
docker compose version
```

Создайте `.env` на VPS. Команда `cp -n` сохраняет уже существующий файл, если вы повторите настройку. Для каждого секрета выполните `openssl rand -hex 32` отдельно и вставьте свои значения в редакторе.

```bash
umask 077
cp -n .env.example .env
openssl rand -hex 32
openssl rand -hex 32
nano .env
```

Уберите `#` перед тремя настройками и замените значения:

```dotenv
APP_DOMAIN=kt6.example.com
POSTGRES_PASSWORD=ВСТАВЬТЕ_ПЕРВЫЙ_СГЕНЕРИРОВАННЫЙ_HEX
JWT_SECRET=ВСТАВЬТЕ_ВТОРОЙ_СГЕНЕРИРОВАННЫЙ_HEX
```

### Если порты 80 и 443 свободны

Запустите конфигурацию для VPS с Caddy. Когда публичный DNS указывает на VPS и Caddy получает входящий трафик, он выпускает сертификат и обслуживает HTTPS. PostgreSQL и Redis остаются во внутренней сети Docker.

```bash
docker compose -f docker-compose.yml -f compose.vps.yml up --build --wait --wait-timeout 120
docker compose -f docker-compose.yml -f compose.vps.yml ps -a
docker compose -f docker-compose.yml -f compose.vps.yml exec api python -m app.cli create-admin --email admin@example.com
```

На VPS используется своя база, поэтому локальный администратор и локальные заявки там отсутствуют. Создайте отдельного обычного пользователя через публичный сайт.

### Если порты уже заняты Nginx

Оставьте `compose.vps.yml` выключенным. Добавьте в `.env` строки `PRODUCTION=true` и `PUBLIC_ORIGIN=https://kt6.example.com` со своим адресом. Запустите обычный `docker compose up --build --wait --wait-timeout 120`. API будет доступен на VPS по `127.0.0.1:8765`. Добавьте отдельный виртуальный хост в существующий Nginx:

```nginx
server {
    listen 80;
    server_name kt6.example.com;
    client_max_body_size 128k;

    location / {
        proxy_pass http://127.0.0.1:8765;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

Проверьте конфигурацию `sudo nginx -t`, примените её `sudo systemctl reload nginx` и выпустите сертификат своим способом. Если установлен Certbot с плагином Nginx, команда — `sudo certbot --nginx -d kt6.example.com`. Чтобы Uvicorn учитывал IP клиента за прокси на обычном Linux Docker bridge, узнайте адрес шлюза командой `docker network inspect helpdesk_default --format '{{(index .IPAM.Config 0).Gateway}}'`, запишите этот адрес в `.env` как `FORWARDED_ALLOW_IPS` и примените `docker compose up -d api`. На сервере за внешним CDN сначала настройте доверие к заголовкам реального IP только от адресов этого CDN в Nginx.

### Проверка перед сдачей

1. Откройте с другого устройства публичный адрес `https://<ваш-домен>`.
2. Проверьте `https://<ваш-домен>/health`. Ответ — `{"status":"ok"}`. Swagger доступен по `/docs`.
3. Пройдите сценарий с созданием заявки, уведомлением и сменой статуса. Для подтверждения фоновой обработки выполните `docker compose logs --tail=40 worker`. На VPS с Caddy добавьте к этой команде те же два флага `-f`, что и при запуске.
4. Сдайте ссылку на репозиторий и публичный URL. В GitHub Actions откройте успешный запуск. Если преподаватель просит показать Compose, выведите `docker compose ps -a`.
5. Для обновления выполните `git pull` и повторите команду `docker compose … up --build --wait --wait-timeout 120` с теми же файлами Compose. Сохраните текущие параметры `.env`. Пароль PostgreSQL задаётся при создании базы, и правка значения в `.env` сама по себе его в существующей базе не меняет.

При недоступности сначала проверьте `docker compose ps -a` и `docker compose logs --tail=60 api migrate worker`. При ошибке HTTPS в варианте с Caddy также проверьте DNS, порты и `docker compose -f docker-compose.yml -f compose.vps.yml logs --tail=60 caddy`.

## Что показать на защите

1. **Аккаунт обычного пользователя.** Зарегистрируйтесь или войдите, создайте заявку, откройте её и проверьте вкладку «Уведомления».
2. **Аккаунт администратора.** В отдельном окне откройте «Очередь поддержки», найдите заявку и смените статус на «В работе». В окне пользователя обновите список и покажите новый статус.
3. **Ролевой запрет.** В Swagger нажмите **Authorize**, введите email в поле `username` и пароль обычного пользователя. Вызовите `GET /admin/tickets`. Ответ — `403 Forbidden`. Повторите с администратором и покажите `200 OK`.
4. **Инфраструктура.** Откройте GitHub Actions, публичный `/health` и лог воркера. Для миграций выполните `docker compose exec api alembic current` и покажите ревизию `0002 (head)`.

| Вопрос преподавателя | Короткий ответ |
| --- | --- |
| Зачем три модуля? | Аккаунты, заявки и уведомления имеют свои роутеры, модели запросов/ответов Pydantic и сервисную логику. |
| Где связь между таблицами? | У пользователя может быть несколько заявок. `tickets.owner_id` ссылается на `users.id`. У каждой заявки одно подтверждение благодаря внешнему ключу и `UNIQUE` на `notifications.ticket_id`. |
| Чем SQLAlchemy отличается от Alembic? | SQLAlchemy описывает модели и выполняет запросы. Alembic применяет последовательные изменения схемы. Первая миграция создаёт пользователей и заявки, вторая добавляет уведомления. |
| Как устроен OAuth2-вход? | Swagger или сайт отправляет form-urlencoded `username` и `password` в `POST /auth/login`. Здесь `username` — это email. При успехе сервер возвращает подписанный JWT, который клиент передаёт в `Authorization: Bearer …`. |
| Как хранятся пароли и проверяются права? | Пароль хранится как хеш Argon2id. Сервер проверяет подпись и срок действия JWT, загружает пользователя из PostgreSQL и проверяет его роль, а для пользовательских заявок ещё и владельца. Токен действует 60 минут. |
| Зачем Redis и почему нужен Celery? | Redis переносит сообщения от API к Celery и хранит счётчики попыток входа. Celery worker создаёт текст подтверждения и помечает запись как доставленную. Celery Beat каждые 20 секунд ставит задачу обработки незавершённых уведомлений. |
| Что будет, если Redis недоступен при создании заявки? | Заявка и ожидающее уведомление записываются одной транзакцией. API пытается поставить задачу сразу после commit. После восстановления Redis периодическая задача обрабатывает ожидающие записи. |
| Чем отличаются CORS и rate limiting? | CORS сообщает браузеру, какому origin разрешены межсайтовые запросы. Redis считает входы за 60 секунд: 10 попыток для сочетания IP и email и 60 с одного IP. При превышении API возвращает `429` с `Retry-After`. |
| Что проверяет GitHub Actions? | При каждом push запускаются база, Redis, воркер, планировщик и API. Тесты проверяют регистрацию, JWT, поиск и изоляцию заявок, ролевые ограничения, уведомления, CORS и лимит входов. |

### Где смотреть код

| Часть | Файлы |
| --- | --- |
| Регистрация, JWT и RBAC | `app/auth/router.py`, `app/auth/service.py`, `app/auth/dependencies.py`, `app/auth/rate_limit.py` |
| Заявки, поиск, статусы | `app/tickets/router.py`, `app/tickets/service.py`, `app/tickets/schemas.py` |
| Уведомления и фоновые задачи | `app/notifications/router.py`, `app/notifications/service.py`, `app/notifications/tasks.py`, `app/celery_app.py` |
| Таблицы и миграции | `app/models.py`, `alembic/versions/` |
| Веб-интерфейс и OpenAPI | `app/web/`, `app/main.py` |
| Контейнеры, тесты и деплой | `Dockerfile`, `docker-compose.yml`, `compose.vps.yml`, `tests/test_api.py`, `.github/workflows/ci.yml` |

### Официальная документация

- [FastAPI — OAuth2 с паролем и JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [Celery — фоновые задачи](https://docs.celeryq.dev/en/stable/userguide/tasks.html)
- [Docker Engine — установка на Ubuntu](https://docs.docker.com/engine/install/ubuntu/)
- [Docker Compose — порядок запуска сервисов](https://docs.docker.com/compose/how-tos/startup-order/)
- [Caddy — автоматический HTTPS](https://caddyserver.com/docs/automatic-https)
- [GitHub Actions — сборка и тестирование Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)
