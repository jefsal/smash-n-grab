# Self-hosting

Install Docker with Compose v2 on an amd64 or arm64 host. From the repository root, build and start the app.

```sh
docker compose up -d --build --pull never
```

Open [localhost:8501](http://localhost:8501). Only the app starts. It needs outbound HTTPS and no database, secrets or data volume. Streamlit caches the release snapshot for an hour. If the release is unavailable, the app requests the last 12 months from DataSF.

To use the published image instead, run `docker compose up -d --pull always --no-build`. Repeat to update. For a source build, run `git pull --ff-only` and repeat the build command. Stop with `docker compose down`.

Set `APP_PORT=8502` in a local `.env` file to change the host port, then recreate the app with `docker compose up -d --pull never`. Update Caddy and Alloy to match. Compose services still reach the app at `app:8501`.

## Public access

Streamlit serves metrics on the app port. Keep the loopback binding and block both the current path and the deprecated alias at the proxy. For Caddy and Cloudflare Tunnel on the same host, add this site to the Caddyfile.

```caddyfile
http://:8080 {
    bind 127.0.0.1
    @metrics path /_stcore/metrics* /st-metrics*
    respond @metrics 404
    reverse_proxy 127.0.0.1:8501
}
```

Reload Caddy. Set the tunnel's public hostname (for example, `map.example.com`) to the HTTP service `http://127.0.0.1:8080`. Point it only at Caddy. Caddy forwards WebSocket upgrades automatically. Verify that the map loads on the public hostname and both metrics paths return 404.

## Monitoring

Choose one setup. Each app has its own scrape target, selected by address and port. Give each app a distinct `job` label. Every panel filters on `job="smash-n-grab"`. Use `instance` to distinguish replicas of the same app.

### Existing Grafana Alloy

Add [the scrape block](../monitoring/alloy.alloy) to Alloy on the host and reload it. Adjust the port, instance name and existing `prometheus.remote_write.metrics_service` receiver as needed. Alloy can send directly to Grafana Cloud without a local Prometheus server. Import [the dashboard](../monitoring/dashboard.json) and select the Cloud Prometheus data source.

### Local Prometheus and Grafana

After starting the app, set a strong password in the environment and start the monitoring profile. Run these commands in Bash.

```bash
read -rsp 'Grafana admin password: ' GF_SECURITY_ADMIN_PASSWORD
export GF_SECURITY_ADMIN_PASSWORD
docker compose --profile monitoring up -d prometheus grafana
```

Sign in as `admin` at [Grafana](http://127.0.0.1:3000) and open **Dashboards > Smash and grab**. Set `GRAFANA_PORT` if port 3000 is occupied. Grafana stores the initial password in its volume. Change it in Grafana after setup. Stop all three services with `docker compose --profile monitoring down`.

## Troubleshooting

- Check `docker compose ps`, `docker compose logs app` and `curl -fsS http://127.0.0.1:8501/_stcore/health`. If the page stays blank behind a proxy, check the WebSocket connection to `/_stcore/stream`.
- For missing metrics, check [Prometheus targets](http://127.0.0.1:9090/targets) or Alloy's scrape status. Visit the app and wait for two 15-second scrapes. New sessions are estimated from connection events. Cache memory appears after use and covers only Streamlit caches.
- For restarts, check `docker stats` and adjust `mem_limit` if needed. Five simultaneous sessions with 396,332 records peaked at 289 MiB on arm64. Compose allows 1 GiB.
