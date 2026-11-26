$ErrorActionPreference = 'Stop'
if (Get-Process -Name PBIDesktop -ErrorAction SilentlyContinue) {
    throw 'Close Power BI Desktop before installing Reorder Prediction.'
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$projectRoot = Join-Path $PSScriptRoot 'RetailOverview'
$archive = [IO.Compression.ZipFile]::OpenRead((Join-Path $PSScriptRoot 'reorder-prediction.zip'))
$pages = 'Instacart_Retail_Intelligence.Report/definition/pages'
$page = "$pages/4d9a74211ed54f2fbced"
$model = 'Instacart_Retail_Intelligence.SemanticModel/definition'
try {
    $reader = New-Object IO.StreamReader($archive.GetEntry('manifest.json').Open())
    try { $manifest = $reader.ReadToEnd() | ConvertFrom-Json }
    finally { $reader.Dispose() }

    $pending = @()
    foreach ($item in $manifest.baseline.PSObject.Properties) {
        $relative = $item.Name
        $isVisual = $relative -match "^$([regex]::Escape($page))/visuals/[a-f0-9]{20}/visual\.json$"
        if (-not ($isVisual -or $relative -in @(
            "$pages/pages.json",
            "$page/page.json",
            "$model/model.tmdl",
            "$model/tables/Reorder Validation Results.tmdl",
            "$model/tables/Reorder Held-out Test.tmdl",
            "$model/tables/Reorder Test Outcomes.tmdl"
        ))) { throw "Unexpected path in package: $relative" }

        $target = Join-Path $projectRoot $relative
        $expected = $manifest.updated.PSObject.Properties[$relative].Value
        $entry = $archive.GetEntry($relative)
        $stream = $entry.Open()
        try { $packageHash = (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash }
        finally { $stream.Dispose() }
        if ($packageHash -ne $expected) { throw "Package checksum failed: $relative" }

        $exists = Test-Path -LiteralPath $target -PathType Leaf
        $current = if ($exists) { (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash }
        if ($current -eq $expected) { continue }
        if ($current -ne $item.Value) { throw "The working project changed since the backup: $target" }
        if ($exists) {
            $file = [IO.File]::Open($target, 'Open', 'ReadWrite', 'None')
            $file.Dispose()
        }

        $priority = if ($relative -eq "$pages/pages.json") { 2 } elseif ($relative -eq "$model/model.tmdl") { 1 } else { 0 }
        $pending += [pscustomobject]@{ Target = $target; Entry = $entry; Hash = $expected; Priority = $priority }
    }

    foreach ($change in ($pending | Sort-Object Priority)) {
        [IO.Directory]::CreateDirectory((Split-Path -Parent $change.Target)) | Out-Null
        [IO.Compression.ZipFileExtensions]::ExtractToFile($change.Entry, $change.Target, $true)
        if ((Get-FileHash -LiteralPath $change.Target -Algorithm SHA256).Hash -ne $change.Hash) {
            throw "Written file verification failed: $($change.Target)"
        }
    }

    $navigationPath = Join-Path $projectRoot "$pages/pages.json"
    $navigation = Get-Content -LiteralPath $navigationPath -Raw | ConvertFrom-Json
    foreach ($id in $navigation.pageOrder) {
        $pageDefinition = Get-Content -LiteralPath (Join-Path $projectRoot "$pages/$id/page.json") -Raw | ConvertFrom-Json
        Write-Output $pageDefinition.displayName
    }
    Write-Output "Applied $($pending.Count) Page 3 file changes."
} finally {
    $archive.Dispose()
}
