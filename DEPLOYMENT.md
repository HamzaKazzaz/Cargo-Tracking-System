# Deployment ve İzleme

Uygulama Render Blueprint ile deploy edilecek şekilde `render.yaml` dosyası içerir. Render servisinin health check yolu `/health` olarak ayarlanmıştır ve Dockerfile üzerinden otomatik deploy edilir.

GitHub Actions içindeki `CD` workflow'u her `main` push'unda Docker imajını oluşturur, konteyneri başlatır ve `/health` endpoint'ini doğrular. Gerçek Render deployment'ı için repository secrets olarak `RENDER_DEPLOY_HOOK_URL` ve canlı servis adresi olan `RENDER_SERVICE_URL` tanımlanır. Bu değerler mevcutsa workflow Render deploy hook'unu tetikler ve canlı `/health` adresini tekrar dener.

Uygulama logları stdout'a tek satırlık JSON olarak yazılır. Her istek için `timestamp`, `level`, `request_id`, `method`, `path`, `status_code` ve `duration_ms` alanları üretilir. Render Log Stream, bu stdout kayıtlarını merkezi log panosunda gösterir.
