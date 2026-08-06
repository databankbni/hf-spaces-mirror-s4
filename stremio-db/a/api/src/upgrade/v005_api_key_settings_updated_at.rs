use sea_orm::{ConnectionTrait, DatabaseConnection};
use crate::error::AppError;

/// Add an `updated_at` column to `api_key_settings`, recording when a key's
/// render settings were last saved. Needed by the Library staleness checker:
/// comparing this against `image_meta.updated_at` per title tells us whether
/// a Library item was rendered before or after the current settings were set,
/// without having to predict the exact rendered cache_key suffix (which is
/// unreliable — predicted "all sources present" suffixes diverge from actual
/// ones whenever a configured source has no data for a given title, e.g.
/// Letterboxd has no ratings for TV series).
///
/// Existing rows get `updated_at = NOW()` on migration (best available
/// approximation — the true last-save time was never recorded before this).
pub async fn run(
    db: &DatabaseConnection,
    _cache_dir: &str,
    _external_cache_only: bool,
) -> Result<(), AppError> {
    db.execute_unprepared(
        "ALTER TABLE api_key_settings ADD COLUMN IF NOT EXISTS updated_at BIGINT",
    )
    .await?;
    db.execute_unprepared(
        "UPDATE api_key_settings SET updated_at = extract(epoch from now())::bigint WHERE updated_at IS NULL",
    )
    .await?;
    tracing::info!("api_key_settings.updated_at column added");
    Ok(())
}