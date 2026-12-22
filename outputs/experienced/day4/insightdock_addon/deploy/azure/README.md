# InsightDock public demo on Azure

Public link: https://insightdock.happyground-50c4d622.westus3.azurecontainerapps.io

Everything lives in resource group **rg-insightdock** (West US 3):

| Piece | Name | What it does |
|---|---|---|
| Azure Database for MySQL (Burstable B1ms, 20 GB) | insightdock-mysql-e3002e | `employees` + `oracle_sh` (918,843 sales rows, total $98,205,831.21) |
| Container registry (Basic) | insightdockacre4f241 | holds the app image, built in Azure from `Dockerfile.azure` |
| Container Apps environment + app | insightdock-env / insightdock | runs `oracle_app.py`, public HTTPS, 0–1 replicas |

- The app reads MySQL with **insightdock_ro** (SELECT only, TLS required). `CHATBOT_ALLOW_MUTATIONS=false`.
- The MySQL password and the Azure OpenAI key are Container Apps **secrets**; other AI settings are env vars.
- Passwords and names are in `~/.insightdock-azure/secrets.env` on the Mac (chmod 600, never in git).
- The Oracle documents ship inside the image (`oracle_docs/`); search is keyword (BM25) because Ollama isn't in Azure.
- It scales to zero when idle: the first visit after a quiet spell takes ~20–30 s. Open it a minute before a demo,
  or keep one copy awake while presenting:
  `az containerapp update -n insightdock -g rg-insightdock --min-replicas 1` (and back to 0 afterwards).

Update the app after code changes: `deploy/azure/redeploy.sh v2` (then v3, …).

Stop paying for it: `az group delete -n rg-insightdock` (deletes all three pieces; the local app is unaffected).

## Email (SMTP)
The app sends dashboards/reports with the same SMTP account as your local InsightDock.
`CHATBOT_SMTP_HOST/PORT/TLS_MODE/USER/FROM` are plain settings; the password is the Container Apps
secret `smtp-password` (`CHATBOT_SMTP_PASSWORD=secretref:smtp-password`). Because the link is public,
`INSIGHTDOCK_PUBLIC=true` limits sending to `INSIGHTDOCK_EMAIL_LIMIT_PER_HOUR` (30) emails per hour for
the whole app and never remembers visitors' addresses. To turn email off, remove the SMTP settings.
Large queries may run up to 30 s (`CHATBOT_SELECT_TIMEOUT_MS=30000`, `CHATBOT_TIMEOUT_SECONDS=30`).
