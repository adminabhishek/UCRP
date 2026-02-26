param(
    [string]$MongoUri = $env:MONGODB_URL,
    [string]$Database = $env:MONGODB_DB_NAME,
    [string]$OutputRoot = ".\backups"
)

if (-not $MongoUri) {
    Write-Error "MONGODB_URL is required."
    exit 1
}

if (-not $Database) {
    Write-Error "MONGODB_DB_NAME is required."
    exit 1
}

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$outputDir = Join-Path $OutputRoot $timestamp
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null

Write-Host "Starting MongoDB backup..."
Write-Host "Database: $Database"
Write-Host "Output: $outputDir"

mongodump --uri="$MongoUri" --db="$Database" --out="$outputDir"
if ($LASTEXITCODE -ne 0) {
    Write-Error "mongodump failed."
    exit $LASTEXITCODE
}

Write-Host "Backup completed successfully."
