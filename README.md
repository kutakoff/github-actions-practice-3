# Практика №5. Debian-пакет syspulse в CI и Nexus APT

Цикл: Go → Linux amd64 → dpkg-deb → Nexus hosted APT → apt install в Ubuntu 22.04.
Версия `1.2.0` хранится только в `main.go`; скрипт автоматически переносит её в пакет.

## Что уже выполнено

Собран статический ELF Linux amd64 и подготовлен `dist/syspulse_1.2.0_amd64.deb`.
Проверены структура архива, метаданные, права 0755, владелец 0:0, SHA256 и отсутствие
динамического интерпретатора. Локальный `.deb` упакован Python-скриптом, поскольку
Docker и `dpkg-deb` в среде выполнения недоступны. В CI применяется именно `dpkg-deb`.

**Nexus, публикация, установка через apt и два успешных запуска GitHub Actions
пока не выполнены. Их результат подтверждается только после запуска ниже.**

## 1. Поднять Nexus и создать APT-репозиторий

Нужны работающий Docker с Compose, Python 3 и доступ в интернет.
Команды выполняются из корня проекта на той же машине, где работает self-hosted runner.

```bash
bash scripts/bootstrap.sh
```

Скрипт запускает Nexus на `http://127.0.0.1:8081`, создаёт GPG-ключ,
репозиторий `syspulse` (`apt/hosted`, `stable`, компонент `main`, `writePolicy: ALLOW`)
и пользователя `deployer` с правами browse/read/add/edit только для этого репозитория.
Данные Nexus сохраняются в Docker volume, секреты — в `.state/nexus.env` с правами 0600.
Если образ Nexus требует завершить первичную настройку или принять условия,
сначала выполните этот шаг в UI, затем повторите bootstrap. Скрипт условия не принимает.
При уже изменённом пароле администратора передайте его через `NEXUS_ADMIN_PASSWORD`.

`config/nexus-public.asc` — открытый ключ, его нужно добавить в Git.
Каталог `.state` с паролями и закрытым ключом в Git не добавлять.

## 2. Репозиторий GitHub и secrets

Используйте репозиторий из практики №3 с уже зарегистрированным self-hosted runner.
Скопируйте в его рабочую копию файлы этого проекта, включая `.github`.
Ветка должна называться `release`. Не удаляйте существующие ветки и работы.

Добавьте три repository secrets через Settings → Secrets and variables → Actions:

| Secret | Значение |
| --- | --- |
| NEXUS_HOST | `127.0.0.1`, если Nexus и runner находятся на одной машине |
| NEXUS_USER | `deployer` из `.state/nexus.env` |
| NEXUS_PASSWORD | сгенерированный пароль из `.state/nexus.env` |

Через авторизованный GitHub CLI значения передаются без вывода пароля:

```bash
set -a
source .state/nexus.env
set +a
printf '%s' "$NEXUS_HOST" | gh secret set NEXUS_HOST
printf '%s' "$NEXUS_USER" | gh secret set NEXUS_USER
printf '%s' "$NEXUS_PASSWORD" | gh secret set NEXUS_PASSWORD
```

URL `127.0.0.1` используется шагом публикации на хосте. Контейнер проверки обращается
к тому же Nexus по имени `nexus` внутри Docker-сети `devops5`.
При другом расположении Nexus задайте repository variables `NEXUS_VERIFY_HOST`
и `NEXUS_DOCKER_NETWORK`, доступные проверочному контейнеру.
`NEXUS_HOST` задаётся без `http://`, порта и пути; используется порт 8081.

## 3. Запуск CI

После добавления секретов и открытого ключа выполните коммит и push в `release`.
Workflow `.github/workflows/publish-deb.yml` запускается по push.
Для кнопки ручного запуска workflow_dispatch файл также должен находиться в default branch.
На self-hosted runner должны быть доступны Docker, Python 3, Bash, curl и file.
Для ARM Mac также нужна включённая поддержка запуска `linux/amd64` в Docker Desktop.

Шаги workflow:

1. Checkout и Go 1.21.13.
2. `CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build`.
3. Генерация `DEBIAN/control` из версии в `main.go`; сборка `dpkg-deb --build --root-owner-group`.
4. HTTP POST `.deb` в корень Nexus APT; проверка `InRelease`, `Packages` и SHA256.
5. Новый `ubuntu:22.04`: подключение `signed-by`, `apt-get update`,
   `apt-get install syspulse=1.2.0`, проверка версии, архитектуры, SHA256 и запуск программы.
6. Сохранение `.deb`, метаданных и журнала проверки в Actions artifact на 7 дней.

После первого Success откройте этот запуск в Actions и выберите **Re-run all jobs**.
Через GitHub CLI можно повторить последний запуск на `release`:

```bash
run_id=$(gh run list --branch release --workflow publish-deb.yml --limit 1 --json databaseId --jq '.[0].databaseId')
gh run rerun "$run_id"
```

Оба запуска должны завершиться Success. `writePolicy: ALLOW` разрешает повторную
публикацию, а `docker run --rm` каждый раз создаёт чистую среду проверки.

## Локальный запуск того же цикла

При доступном Go 1.21+ и уже выполненном bootstrap:

```bash
set -a
source .state/nexus.env
set +a
bash scripts/build.sh
bash scripts/package.sh
bash scripts/publish.sh
bash scripts/verify.sh
```

На Linux `package.sh` использует установленный `dpkg-deb`; на macOS — `dpkg-deb`
в контейнере Ubuntu. Офлайн-скрипт `tools/build_deb_portable.py` используется только
как резервный упаковщик и не заменяет требуемую CI-сборку.

## Что исправлено в шаблоне задания

- Для Nexus APT используется POST в `/repository/syspulse/` вместо PUT по вымышленному пути.
- Для hosted APT создаётся обязательный GPG-ключ; клиент использует `signed-by`.
- У APT применяется deployment policy `ALLOW`; Maven-политики Snapshot/Release здесь не нужны.
- Убран `-t` из `docker run`: CI не выделяет терминал. Ошибки apt не подавляются.
- macOS-раннер упаковывает `.deb` через Ubuntu; GNU `grep -P` на хосте не требуется.

Подпись метаданных проверяется через `signed-by`; TLS в локальном HTTP-стенде не настроен.

## Подтверждения для сдачи

Сохраните после реального запуска: настройки `apt/hosted` с ALLOW, пакет в Browse Nexus,
три названия GitHub Secrets без значений, online self-hosted runner, два Success на одном
коммите, вывод dpkg-deb, успешные apt update/install и `syspulse 1.2.0`.
Не прикладывайте `.state`, пароли, закрытый ключ и регистрационные токены runner.

Документация: [Sonatype APT](https://help.sonatype.com/en/apt-repositories.html),
[Nexus REST API](https://help.sonatype.com/en/api-reference.html).
