После `bash scripts/bootstrap.sh` здесь появится `nexus-public.asc`.
Добавьте этот открытый ключ в Git перед запуском workflow. Закрытый ключ находится
в `.state/nexus-private.asc`, исключён из Git и в архив результата не включается.
