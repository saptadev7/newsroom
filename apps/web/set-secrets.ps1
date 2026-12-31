param()

$root = "D:\newsroom\apps\web"
$envFile = Join-Path $root ".env.local"
$secrets = @("DATABASE_URL", "SESSION_SECRET", "ADMIN_PASSWORD")

foreach ($name in $secrets) {
  $line = Get-Content $envFile | Where-Object { $_.StartsWith($name + "=") }
  if (-not $line) { Write-Host "missing $name"; continue }
  $value = ($line -split "=", 2)[1]
  Write-Host "setting $name..."
  $value | npx wrangler secret put $name --config (Join-Path $root "wrangler.jsonc")
}
