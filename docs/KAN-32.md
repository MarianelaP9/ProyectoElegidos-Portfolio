# KAN-32 — Operación de la instalación independiente

El manual histórico de operación del equipo se preservó en el archivo privado de preparación. Se retiran instrucciones sobre su VPS, respaldos y medios reales. Las responsabilidades históricas permanecen atribuidas al equipo: Jose Luis Moris (infraestructura y respaldos), Vicente Rojas (contenedores y workflows) y Bastián Zamora (fichas y contenidos).

Las instrucciones vigentes de instalación, acceso, pruebas y administración están en el [README](../README.md). Para iniciar use `docker compose up -d --build --wait`; para detener conservando datos, `docker compose down`. El generador `scripts/init_env.py` preserva un `.env` existente; no cambie las claves de una base inicializada sin planificar su rotación.

La administración mantiene los permisos originales, el cierre auditado y la publicación explícita de resultados. Los votos permanecen inmutables por cuenta y evento. El perfil académico pendiente no borra votos ni sustituye la habilitación global. La demo incluye un administrador auditor, que no vota.

Los volúmenes son exclusivos del proyecto Compose `elegidos-*`. No ejecute procedimientos del servidor original ni conecte datos reales. Esta distribución no instala cron, Caddy ni herramientas globales de respaldo.
