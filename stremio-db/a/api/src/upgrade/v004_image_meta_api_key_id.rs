use sea_orm::{ConnectionTrait, DatabaseConnection};

use crate::error::AppError;

/// Add an `api_key_id` column to `image_meta`, recording which API key's
/// settings a cache entry was rendered with. Nullable — existing rows (and
/// future renders through the free/demo key, which has no `ApiKeys` row)
/// have no attribution and are treated as "Default" by the admin UI.
///
/// Pure schema change; no backfill is possible since the information this
/// column captures was never recorded before this migration ran.
pub async fn run(
    db: &DatabaseConnection,
    _cache_dir: &str,
    _external_cache_only: bool,
) -> Result<(), AppError> {
    db.execute_unprepared(
        "ALTER TABLE image_meta ADD COLUMN IF NOT EXISTS api_key_id INTEGER",
    )
    .await?;
    tracing::info!("image_meta.api_key_id column added");
    Ok(())
}
