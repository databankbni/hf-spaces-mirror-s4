use serde::Deserialize;
use crate::error::AppError;
use std::net::SocketAddr;
use std::sync::Arc;
use std::sync::OnceLock;

#[derive(Debug, Clone, Deserialize)]
pub struct AddonManifest {
    pub name: String,
    #[serde(default)]
    pub catalogs: Vec<serde_json::Value>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct AddonEntry {
    pub manifest: AddonManifest,
    #[serde(rename = "transportUrl")]
    pub transport_url: String,
}

#[derive(Debug, Deserialize)]
struct AddonCollectionResult {
    addons: Vec<AddonEntry>,
}

#[derive(Debug, Deserialize)]
struct StremioApiError {
    message: String,
    #[serde(default)]
    code: i64,
}

#[derive(Debug, Deserialize)]
struct AddonCollectionResponse {
    result: Option<AddonCollectionResult>,
    error: Option<StremioApiError>,
}

/// Fetches the full installed-addon collection for a Stremio account.
pub async fn get_addon_collection(
    client: &reqwest::Client,
    auth_key: &str,
) -> Result<Vec<AddonEntry>, AppError> {
    let body = serde_json::json!({ "authKey": auth_key, "update": false });
    let resp: AddonCollectionResponse = client
        .post("https://api.strem.io/api/addonCollectionGet")
        .json(&body)
        .send()
        .await
        .map_err(|e| AppError::Other(format!("stremio addonCollectionGet request failed: {e}")))?
        .json()
        .await
        .map_err(|e| AppError::Other(format!("stremio addonCollectionGet parse failed: {e}")))?;

    if let Some(err) = resp.error {
        return Err(AppError::Other(format!(
            "stremio API error {}: {}",
            err.code, err.message
        )));
    }

    Ok(resp.result.map(|r| r.addons).unwrap_or_default())
}

/// Keeps only addons that expose at least one catalog, excluding any whose
/// manifest name matches (case-insensitively) an entry in `exclude_names`.
pub fn filter_catalog_addons(addons: Vec<AddonEntry>, exclude_names: &[String]) -> Vec<AddonEntry> {
    addons
        .into_iter()
        .filter(|a| !a.manifest.catalogs.is_empty())
        .filter(|a| {
            !exclude_names
                .iter()
                .any(|ex| ex.eq_ignore_ascii_case(&a.manifest.name))
        })
        .collect()
}

#[derive(Debug, Clone, Deserialize)]
pub struct LibraryItem {
    #[serde(rename = "_id")]
    pub id: String,
    #[serde(default)]
    pub removed: bool,
    #[serde(default)]
    pub name: String,
    #[serde(rename = "type", default)]
    pub item_type: String,
}

#[derive(Debug, Deserialize)]
struct DatastoreGetResponse {
    result: Option<Vec<LibraryItem>>,
    error: Option<StremioApiError>,
}

/// Fetches the account's library items, pre-filtered to non-removed entries
/// with a real IMDb id (`tt...`) — the only ones that can map to an
/// `image_meta` cache entry.
pub async fn get_library_items(
    client: &reqwest::Client,
    auth_key: &str,
) -> Result<Vec<LibraryItem>, AppError> {
    let body = serde_json::json!({
        "authKey": auth_key,
        "collection": "libraryItem",
        "ids": [],
        "all": true
    });
    let resp: DatastoreGetResponse = client
        .post("https://api.strem.io/api/datastoreGet")
        .json(&body)
        .send()
        .await
        .map_err(|e| AppError::Other(format!("stremio datastoreGet request failed: {e}")))?
        .json()
        .await
        .map_err(|e| AppError::Other(format!("stremio datastoreGet parse failed: {e}")))?;

    if let Some(err) = resp.error {
        return Err(AppError::Other(format!(
            "stremio API error {}: {}",
            err.code, err.message
        )));
    }

    let items = resp.result.unwrap_or_default();
    Ok(items
        .into_iter()
        .filter(|i| !i.removed)
        .filter(|i| i.id.starts_with("tt"))
        .collect())
}
#[derive(Debug, Deserialize)]
pub struct CatalogMeta {
    pub id: String,
    #[serde(rename = "type", default)]
    pub meta_type: String,
}

#[derive(Debug, Deserialize)]
struct CatalogResponse {
    #[serde(default)]
    metas: Vec<CatalogMeta>,
}

/// Fetches every meta ID currently in a catalog, paginating via Stremio's
/// `skip=` addon protocol until a short/empty page is returned.
pub async fn fetch_catalog_ids(
    client: &reqwest::Client,
    transport_url: &str,
    catalog_type: &str,
    catalog_id: &str,
) -> Result<Vec<String>, AppError> {
    let base = transport_url
        .trim_end_matches("manifest.json")
        .trim_end_matches('/');
    let mut all_ids = Vec::new();
    let mut skip = 0usize;
    loop {
        let url = if skip == 0 {
            format!("{base}/catalog/{catalog_type}/{catalog_id}.json")
        } else {
            format!("{base}/catalog/{catalog_type}/{catalog_id}/skip={skip}.json")
        };
        let resp: CatalogResponse = client
            .get(&url)
            .send()
            .await
            .map_err(|e| AppError::Other(format!("catalog fetch failed ({url}): {e}")))?
            .json()
            .await
            .map_err(|e| AppError::Other(format!("catalog parse failed ({url}): {e}")))?;
        let count = resp.metas.len();
        if count == 0 {
            break;
        }
        all_ids.extend(resp.metas.into_iter().map(|m| m.id));
        if count < 100 {
            break;
        }
        skip += count;
        if skip > 5000 {
            break;
        }
    }
    Ok(all_ids)
}

/// Maps a raw Stremio catalog meta ID to the `image_meta.cache_key` prefix(es)
/// that correspond to it. Real IMDb IDs (`tt...`) map to `imdb/tt...`.
/// TMDB-native IDs (`tmdb:12345`) map to `tmdb/movie-12345` or
/// `tmdb/series-12345` depending on catalog type. Unknown ID namespaces
/// (e.g. `kitsu:`) return no prefixes -- nothing safe to purge for those.
pub fn id_to_cache_prefixes(raw_id: &str, catalog_type: &str) -> Vec<String> {
    if raw_id.starts_with("tt") {
        return vec![format!("imdb/{raw_id}")];
    }
    if let Some(num) = raw_id.strip_prefix("tmdb:") {
        let kind = if catalog_type == "series" { "series" } else { "movie" };
        return vec![format!("tmdb/{kind}-{num}")];
    }
    vec![]
}
const CLOUDFLARE_PURGE_URL: &str = "https://opdb-proxy.fta7700.workers.dev/internal/purge";

/// Best-effort Cloudflare edge-cache purge. Converts the same cache_key
/// prefixes used for the Postgres purge into Cache-Tag values and asks the
/// Worker to purge them. Never fails the caller: the Postgres purge is the
/// source of truth, and the edge cache would naturally expire in 7 days
/// regardless, so a failed edge purge here is logged, not propagated.
struct Ipv4OnlyResolver {
    resolver: std::sync::Arc<hickory_resolver::TokioAsyncResolver>,
}

impl Ipv4OnlyResolver {
    fn new() -> Self {
        let mut opts = hickory_resolver::config::ResolverOpts::default();
        opts.ip_strategy = hickory_resolver::config::LookupIpStrategy::Ipv4Only;
        let resolver = hickory_resolver::TokioAsyncResolver::tokio(
            hickory_resolver::config::ResolverConfig::default(),
            opts,
        );
        Self { resolver: std::sync::Arc::new(resolver) }
    }
}

impl reqwest::dns::Resolve for Ipv4OnlyResolver {
    fn resolve(&self, name: reqwest::dns::Name) -> reqwest::dns::Resolving {
        let resolver = self.resolver.clone();
        Box::pin(async move {
            let host = name.as_str().to_string();
            let __resolve_start = std::time::Instant::now();
            let lookup_result = resolver.lookup_ip(host.as_str()).await;
            let __resolve_elapsed = __resolve_start.elapsed();
            tracing::warn!(host = %host, elapsed_ms = __resolve_elapsed.as_millis(), "ipv4-only resolver (hickory): lookup completed");
            let lookup = lookup_result
                .map_err(|e| Box::new(e) as Box<dyn std::error::Error + Send + Sync>)?;
            let v4: Vec<SocketAddr> = lookup.iter().map(|ip| SocketAddr::new(ip, 443)).collect();
            if v4.is_empty() {
                return Err(Box::new(std::io::Error::new(
                    std::io::ErrorKind::NotFound,
                    "no ipv4 addresses found for host",
                )) as Box<dyn std::error::Error + Send + Sync>);
            }
            Ok(Box::new(v4.into_iter()) as reqwest::dns::Addrs)
        })
    }
}

/// Dedicated IPv4-only client for reaching the Cloudflare Worker. HF's
/// container appears unable to route outbound IPv6 (opdb-proxy.fta7700.workers.dev
/// resolves to both A and AAAA records; connect attempts time out, consistent
/// with the same class of IPv6-egress issue already documented for Supabase's
/// direct-connection host). Forcing IPv4 here avoids touching the shared
/// `state.http` client used for every other outbound call.
static IPV4_ONLY_CLIENT: OnceLock<reqwest::Client> = OnceLock::new();

/// Returns a process-wide, lazily-built IPv4-only client, reused across every
/// call rather than rebuilt from scratch each time. Rebuilding per-call meant
/// every purge paid a full fresh TCP+TLS handshake cost with no connection
/// reuse — plausible cause of intermittent post-DNS timeouts observed even
/// though DNS resolution itself was consistently fast (12-57ms). Reusing one
/// client lets subsequent calls benefit from a warm, pooled connection.
fn get_ipv4_only_client() -> &'static reqwest::Client {
    IPV4_ONLY_CLIENT.get_or_init(|| {
        reqwest::Client::builder()
            .dns_resolver(Arc::new(Ipv4OnlyResolver::new()))
            .timeout(std::time::Duration::from_secs(15))
            .pool_idle_timeout(std::time::Duration::from_secs(90))
            .build()
            .expect("failed to build ipv4-only client")
    })
}

pub async fn purge_cloudflare_tags(_client: &reqwest::Client, prefixes: &[String]) -> Result<u64, String> {
    let secret = match std::env::var("OPDB_PURGE_SECRET") {
        Ok(s) if !s.is_empty() => s,
        _ => {
            tracing::warn!("OPDB_PURGE_SECRET not set, skipping Cloudflare edge purge");
            return Err("OPDB_PURGE_SECRET not set".to_string());
        }
    };

    let tags: Vec<String> = prefixes
        .iter()
        .filter_map(|p| p.split_once('/'))
        .map(|(id_type, id_value)| format!("id:{id_type}:{id_value}"))
        .collect();

    if tags.is_empty() {
        return Ok(0);
    }

    let body = serde_json::json!({ "tags": tags });
    let cf_client = get_ipv4_only_client();

    const MAX_ATTEMPTS: u32 = 3;
    let mut last_err: String = String::new();

    for attempt in 1..=MAX_ATTEMPTS {
        let result = cf_client
            .post(CLOUDFLARE_PURGE_URL)
            .bearer_auth(&secret)
            .json(&body)
            .send()
            .await;

        match result {
            Ok(resp) if resp.status().is_success() => {
                if attempt > 1 {
                    tracing::info!("cloudflare edge purge ok: {} tags (succeeded on attempt {})", tags.len(), attempt);
                } else {
                    tracing::info!("cloudflare edge purge ok: {} tags", tags.len());
                }
                return Ok(tags.len() as u64);
            }
            Ok(resp) => {
                let status = resp.status();
                last_err = format!("cloudflare purge failed: status {status}");
                tracing::warn!("cloudflare edge purge failed (attempt {}/{}): status {}", attempt, MAX_ATTEMPTS, status);
            }
            Err(e) => {
                let mut chain = format!("{e}");
                let mut src = std::error::Error::source(&e);
                while let Some(s) = src {
                    chain.push_str(&format!(" <- {s}"));
                    src = s.source();
                }
                last_err = format!("cloudflare purge request failed: {chain}");
                tracing::warn!("cloudflare edge purge request failed (attempt {}/{}): {chain}", attempt, MAX_ATTEMPTS);
            }
        }

        if attempt < MAX_ATTEMPTS {
            let backoff_secs = 2u64.pow(attempt - 1); // 1s, 2s
            tokio::time::sleep(std::time::Duration::from_secs(backoff_secs)).await;
        }
    }

    tracing::warn!("cloudflare edge purge exhausted {} attempts, giving up", MAX_ATTEMPTS);
    Err(format!("{last_err} (after {MAX_ATTEMPTS} attempts)"))
}

/// Fetches raw library items across all ID namespaces (tt*, tmdb:*, etc.),
/// filtered to non-removed only. Unlike `get_library_items`, this preserves
/// the full raw JSON per item so it can be round-tripped through
/// `datastore_put` (e.g. soft-deleting via `removed: true`) without losing
/// any fields Stremio expects to see unchanged.
pub async fn get_library_items_raw(
    client: &reqwest::Client,
    auth_key: &str,
) -> Result<Vec<serde_json::Value>, AppError> {
    let body = serde_json::json!({
        "authKey": auth_key,
        "collection": "libraryItem",
        "ids": [],
        "all": true
    });
    let resp: serde_json::Value = client
        .post("https://api.strem.io/api/datastoreGet")
        .json(&body)
        .send()
        .await
        .map_err(|e| AppError::Other(format!("stremio datastoreGet request failed: {e}")))?
        .json()
        .await
        .map_err(|e| AppError::Other(format!("stremio datastoreGet parse failed: {e}")))?;

    if let Some(err) = resp.get("error") {
        return Err(AppError::Other(format!("stremio API error: {err}")));
    }

    let items = resp
        .get("result")
        .and_then(|r| r.as_array())
        .cloned()
        .unwrap_or_default();

    Ok(items
        .into_iter()
        .filter(|i| !i.get("removed").and_then(|r| r.as_bool()).unwrap_or(false))
        .collect())
}

/// Pushes library item changes (updates, or soft-deletes via `removed: true`)
/// back to Stremio's account API.
pub async fn datastore_put(
    client: &reqwest::Client,
    auth_key: &str,
    changes: Vec<serde_json::Value>,
) -> Result<(), AppError> {
    let body = serde_json::json!({
        "authKey": auth_key,
        "collection": "libraryItem",
        "changes": changes
    });
    let resp: serde_json::Value = client
        .post("https://api.strem.io/api/datastorePut")
        .json(&body)
        .send()
        .await
        .map_err(|e| AppError::Other(format!("stremio datastorePut request failed: {e}")))?
        .json()
        .await
        .map_err(|e| AppError::Other(format!("stremio datastorePut parse failed: {e}")))?;

    if let Some(err) = resp.get("error") {
        return Err(AppError::Other(format!("stremio API error: {err}")));
    }

    Ok(())
}

/// Classifies a library item's poster URL by its real serving origin, to
/// distinguish current (OPDB) posters from stale snapshots frozen at
/// add-time (RPDB free-key, Cinemeta/metahub, raw TMDB, Amazon CDN, or
/// anything unrecognized).
pub fn classify_poster_origin(poster: &str) -> &'static str {
    if poster.is_empty() {
        "none"
    } else if poster.contains("opdb-proxy.fta7700.workers.dev") {
        "opdb"
    } else if poster.contains("ratingposterdb.com") {
        "rpdb_free"
    } else if poster.contains("metahub.space") {
        "cinemeta"
    } else if poster.contains("image.tmdb.org") {
        "tmdb_raw"
    } else if poster.contains("media-amazon.com") {
        "amazon"
    } else {
        "other"
    }
}

const AIOMETADATA_META_BASE: &str = "https://aiometadata.stremio.ru/stremio/751a3156-040e-468a-97aa-bc8d95d22571";

/// Fetches AIOMetadata's current poster/background/logo for a single title.
/// Used by Library Refresh to patch a stale Library snapshot in place
/// (non-destructive — never touches `removed`), rather than deleting it.
pub async fn fetch_fresh_meta(
    client: &reqwest::Client,
    id: &str,
    item_type: &str,
) -> Result<(Option<String>, Option<String>, Option<String>), AppError> {
    let url = format!("{AIOMETADATA_META_BASE}/meta/{item_type}/{id}.json");
    let resp: serde_json::Value = client
        .get(&url)
        .send()
        .await
        .map_err(|e| AppError::Other(format!("aiometadata meta fetch failed ({url}): {e}")))?
        .json()
        .await
        .map_err(|e| AppError::Other(format!("aiometadata meta parse failed ({url}): {e}")))?;

    let meta = resp.get("meta");
    let poster = meta.and_then(|m| m.get("poster")).and_then(|v| v.as_str()).map(|s| s.to_string());
    let background = meta.and_then(|m| m.get("background")).and_then(|v| v.as_str()).map(|s| s.to_string());
    let logo = meta.and_then(|m| m.get("logo")).and_then(|v| v.as_str()).map(|s| s.to_string());

    Ok((poster, background, logo))
}
