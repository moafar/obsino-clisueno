# Ejecutar únicamente tras autorización, desde Windows y con el usuario propietario de WSL.
# Se registra DESHABILITADA. No arranca el pipeline ni modifica una tarea existente.
[CmdletBinding(SupportsShouldProcess=$true)]
param(
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^[a-zA-Z0-9_.-]+$')]
    [string]$Distribution,
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^[a-zA-Z0-9_.-]+$')]
    [string]$LinuxUser,
    [Parameter(Mandatory=$true)]
    [string]$WindowsUser,
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^/[a-zA-Z0-9_./-]+$')]
    [string]$RepoRoot,
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^/[a-zA-Z0-9_./-]+$')]
    [string]$InputRoot,
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^/[a-zA-Z0-9_./-]+$')]
    [string]$ArchiveDest,
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^/[a-zA-Z0-9_./-]+$')]
    [string]$Mount,
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^[a-zA-Z_][a-zA-Z0-9_]*$')]
    [string]$TableId,
    [ValidatePattern('^[a-zA-Z0-9_.-]+$')]
    [string]$TaskName = 'OBSINO-PSG-Diario'
)
$ErrorActionPreference = 'Stop'
if ((Get-TimeZone).Id -ne 'SA Pacific Standard Time') {
    throw 'La zona horaria Windows no coincide con Colombia. No se registra la tarea.'
}
if ($TableId -eq 'tbl_psg_legacy_prd') {
    throw 'No se permite la tabla legacy.'
}
if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    throw 'Ya existe una tarea con ese nombre. No se sobrescribe.'
}
$wsl = Join-Path $env:SystemRoot 'System32\wsl.exe'
if (-not (Test-Path -LiteralPath $wsl -PathType Leaf)) {
    throw 'wsl.exe no disponible en la ruta esperada.'
}
$RepoRoot = $RepoRoot.TrimEnd('/')
# Los parámetros de CLI se restringen a tokens sin espacios ni caracteres de shell.
$arguments = "-d $Distribution -u $LinuxUser --exec $RepoRoot/.venv/bin/python $RepoRoot/scripts/run_psg_daily.py --input-root $InputRoot --archive-dest $ArchiveDest --mount $Mount --table-id $TableId"
$action = New-ScheduledTaskAction -Execute $wsl -Argument $arguments
$trigger = New-ScheduledTaskTrigger -Daily -At ([datetime]::Today.AddHours(3))
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -Disable
if ($PSCmdlet.ShouldProcess($TaskName, 'Registrar tarea diaria deshabilitada')) {
    # Desde PowerShell nativo: evitar ventana modal al invocar desde WSL.
    $secret = Read-Host "Contraseña de la cuenta Windows $WindowsUser" -AsSecureString
    if ($null -eq $secret -or $secret.Length -eq 0) {
        throw 'Contraseña no proporcionada.'
    }
    try {
        $credential = [pscredential]::new($WindowsUser, $secret)
        # La contraseña se solicita localmente; no se registra ni se guarda en Git.
        Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
            -User $credential.UserName -Password ($credential.GetNetworkCredential().Password) -RunLevel Limited `
            -Description 'OBSINO PSG diario, 03:00 Colombia, recuperación y registro local.'
    }
    finally {
        Remove-Variable credential -ErrorAction SilentlyContinue
        $secret.Dispose()
        Remove-Variable secret -ErrorAction SilentlyContinue
    }
}
