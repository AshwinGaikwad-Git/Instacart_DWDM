$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$projectRoot = Join-Path $PSScriptRoot 'RetailOverview'
$repairArchive = Join-Path $PSScriptRoot 'backups/customer-segmentation-repair-files.zip'
$beforeArchive = Join-Path $PSScriptRoot 'backups/customer-segmentation-repair-before-20261122-201827.zip'
$paths = @(
    'Instacart_Retail_Intelligence.SemanticModel/definition/model.tmdl',
    'Instacart_Retail_Intelligence.Report/definition/pages/pages.json'
)
$before = [IO.Compression.ZipFile]::OpenRead($beforeArchive)
$repair = [IO.Compression.ZipFile]::OpenRead($repairArchive)
try {
    $pending = @()
    foreach ($relativePath in $paths) {
        $target = Join-Path $projectRoot $relativePath
        $currentHash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
        $savedStream = $before.GetEntry($relativePath).Open()
        $repairStream = $repair.GetEntry($relativePath).Open()
        try {
            $savedHash = (Get-FileHash -InputStream $savedStream -Algorithm SHA256).Hash
            $repairHash = (Get-FileHash -InputStream $repairStream -Algorithm SHA256).Hash
        } finally {
            $savedStream.Dispose()
            $repairStream.Dispose()
        }
        if ($currentHash -eq $repairHash) { continue }
        if ($currentHash -ne $savedHash) { throw "The project changed since diagnosis: $target" }
        $pending += $relativePath
    }
    foreach ($relativePath in $pending) {
        $target = Join-Path $projectRoot $relativePath
        [IO.Compression.ZipFileExtensions]::ExtractToFile($repair.GetEntry($relativePath), $target, $true)
    }
    $pages = Get-Content -LiteralPath (Join-Path $projectRoot $paths[1]) -Raw | ConvertFrom-Json
    foreach ($id in $pages.pageOrder) {
        $pageRoot = Join-Path $projectRoot "Instacart_Retail_Intelligence.Report/definition/pages/$id"
        $page = Get-Content -LiteralPath (Join-Path $pageRoot 'page.json') -Raw | ConvertFrom-Json
        $page.displayName
    }
} finally {
    $repair.Dispose()
    $before.Dispose()
}
