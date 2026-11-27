# PetCare Lima - Gestión de citas (prototipo local)

Requisito único: Docker Desktop (o Docker Engine + plugin compose).

## Ejecutar
    cp .env.example .env          # cambie las claves
    docker compose up -d --build
    open http://localhost:8080    # interfaz web; la API está en /citas

## Estructura
    docker-compose.yml   4 servicios: nginx, app1, app2, db  (+ volumen pgdata, redes frontend/backend)
    app/                 API Flask + interfaz mínima
    db/01-init.sh        esquema y usuario app_user (sin DELETE ni DDL)
    nginx/nginx.conf     balanceador round robin con reintento
    scripts/             backup.sh, restore.sh, count.sh, smoke_test.sh, loadtest.py, stats.sh
    evidencias/          capturas y salidas de las pruebas (guarde aquí sus resultados)

## Comandos útiles
    scripts/smoke_test.sh                 # P1
    scripts/backup.sh                     # respaldo
    scripts/restore.sh backups/X.sql petcare_restore && scripts/count.sh petcare_restore
    python3 scripts/loadtest.py --users 20 --requests 25
    docker compose logs -f nginx          # ver qué instancia atiende (upstream=...)
    docker compose down                   # apaga, CONSERVA datos
    docker compose down -v                # apaga y BORRA el volumen (¡pierde datos!)
