$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.\.venv\Scripts\python.exe')) { & .\setup.cmd; if ($LASTEXITCODE -ne 0) { throw 'Setup failed.' } }
$env:JES_ACCOUNTS = '0'
$env:JES_HYBRID = '1'
function Set-Provider([string]$Name, [string]$KeyVar, [string]$ModelVar) {
    $secret = Read-Host "$Name API key (Enter to skip)" -AsSecureString
    if ($secret.Length -eq 0) { [Environment]::SetEnvironmentVariable($KeyVar, $null, 'Process'); [Environment]::SetEnvironmentVariable($ModelVar, $null, 'Process'); return }
    $models = Read-Host "$Name exact API model IDs, comma separated (from provider console)"
    if ([string]::IsNullOrWhiteSpace($models)) { throw "No model ID supplied for $Name" }
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try { [Environment]::SetEnvironmentVariable($KeyVar, [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr), 'Process') } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
    [Environment]::SetEnvironmentVariable($ModelVar, $models, 'Process')
}
try {
    Set-Provider 'OpenAI' 'OPENAI_API_KEY' 'JES_OPENAI_MODELS'
    Set-Provider 'Anthropic Claude' 'ANTHROPIC_API_KEY' 'JES_ANTHROPIC_MODELS'
    Set-Provider 'Google Gemini / hosted Gemma' 'GEMINI_API_KEY' 'JES_GEMINI_MODELS'
    Set-Provider 'xAI Grok' 'XAI_API_KEY' 'JES_GROK_MODELS'
    Write-Host 'Open http://127.0.0.1:8765 after startup. Cloud requires explicit confirmation.'
    & .\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8765
} finally {
    foreach ($var in @('OPENAI_API_KEY','ANTHROPIC_API_KEY','GEMINI_API_KEY','XAI_API_KEY','JES_OPENAI_MODELS','JES_ANTHROPIC_MODELS','JES_GEMINI_MODELS','JES_GROK_MODELS','JES_HYBRID')) { [Environment]::SetEnvironmentVariable($var,$null,'Process') }
}
