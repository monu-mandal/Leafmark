$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$target = Join-Path $root '.env'
if (Test-Path $target) { Write-Host '.env already exists; keeping your settings.'; exit 0 }
function RandomBytes([int]$size) {
  $bytes = New-Object byte[] $size
  $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
  try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
  return ,$bytes
}
$db = [BitConverter]::ToString((RandomBytes 24)).Replace('-','').ToLowerInvariant()
$minio = [BitConverter]::ToString((RandomBytes 24)).Replace('-','').ToLowerInvariant()
$key = [Convert]::ToBase64String((RandomBytes 32)).Replace('+','-').Replace('/','_')
$content = Get-Content -Raw (Join-Path $root '.env.example')
$content = $content.Replace('POSTGRES_PASSWORD=GENERATE_ME',"POSTGRES_PASSWORD=$db").Replace('MINIO_ROOT_PASSWORD=GENERATE_ME',"MINIO_ROOT_PASSWORD=$minio").Replace('FILE_ENCRYPTION_KEY=GENERATE_ME',"FILE_ENCRYPTION_KEY=$key")
[IO.File]::WriteAllText($target,$content,(New-Object Text.UTF8Encoding($false)))
Write-Host 'Created .env with fresh secrets. Keep it private.'
