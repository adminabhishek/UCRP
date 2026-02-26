param(
    [Parameter(Mandatory = $true)]
    [string]$BackupPath,
    [string]$MongoUri = $env:MONGODB_URL,
    [string]$Database = $env:MONGODB_DB_NAME,
    [switch]$DropFirst
)

if (-not (Test-Path $BackupPath)) {
    Write-Error "Backup path does not exist: $BackupPath"
    exit 1
}

if (-not $MongoUri) {
    Write-Error "MONGODB_URL is required."
    exit 1
}

if (-not $Database) {
    Write-Error "MONGODB_DB_NAME is required."
    exit 1
}

$dbPath = Join-Path $BackupPath $Database
if (-not (Test-Path $dbPath)) {
    Write-Error "Database folder not found in backup path: $dbPath"
    exit 1
}

$args = @("--uri=$MongoUri", "--db=$Database", "$dbPath")
if ($DropFirst) {
    $args = @("--drop") + $args
}

Write-Host "Starting MongoDB restore..."
Write-Host "Database: $Database"
Write-Host "Backup: $dbPath"

mongorestore @args
if ($LASTEXITCODE -ne 0) {
    Write-Error "mongorestore failed."
    exit $LASTEXITCODE
}

Write-Host "Restore completed successfully."
