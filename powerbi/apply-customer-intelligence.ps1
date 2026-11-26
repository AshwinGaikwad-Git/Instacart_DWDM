$ErrorActionPreference = 'Stop'
if (Get-Process -Name PBIDesktop -ErrorAction SilentlyContinue) {
    throw 'Close Power BI Desktop before installing the Customer Intelligence page.'
}
Add-Type -AssemblyName System.IO.Compression.FileSystem

$projectRoot = Join-Path $PSScriptRoot 'RetailOverview'
$archive = [IO.Compression.ZipFile]::OpenRead((Join-Path $PSScriptRoot 'customer-intelligence.zip'))
$pageRoot = 'Instacart_Retail_Intelligence.Report/definition/pages/f46556f667614abad82b'
$modelRoot = 'Instacart_Retail_Intelligence.SemanticModel/definition'
try {
    $reader = New-Object IO.StreamReader($archive.GetEntry('manifest.json').Open())
    try { $manifest = $reader.ReadToEnd() | ConvertFrom-Json }
    finally { $reader.Dispose() }

    $write = @()
    $remove = @()
    foreach ($item in $manifest.baseline.PSObject.Properties) {
        $relative = $item.Name
        $visualPath = $relative -match "^$([regex]::Escape($pageRoot))/visuals/[a-f0-9]{20}/visual\.json$"
        if (-not ($visualPath -or $relative -in @(
            "$pageRoot/page.json",
            "$modelRoot/model.tmdl",
            "$modelRoot/tables/Customer Intelligence Customers.tmdl"
        ))) {
            throw "Unexpected path in patch: $relative"
        }
        $target = Join-Path $projectRoot $relative
        $exists = Test-Path -LiteralPath $target -PathType Leaf
        $current = if ($exists) { (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash }
        $isRemoval = $relative -in $manifest.removed
        if ($isRemoval) {
            if (-not $visualPath) { throw "Unexpected removal: $relative" }
            if (-not $exists) { continue }
        } else {
            $expected = $manifest.updated.PSObject.Properties[$relative].Value
            $entry = $archive.GetEntry($relative)
            $stream = $entry.Open()
            try { $packageHash = (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash }
            finally { $stream.Dispose() }
            if ($packageHash -ne $expected) { throw "Package checksum failed: $relative" }
            if ($current -eq $expected) { continue }
        }
        if ($current -ne $item.Value) { throw "The working project changed since the backup: $target" }
        if ($exists) {
            $file = [IO.File]::Open($target, 'Open', 'ReadWrite', 'None')
            $file.Dispose()
        }
        if ($isRemoval) {
            $remove += $target
        } else {
            $write += [pscustomobject]@{ Target = $target; Entry = $entry; Hash = $expected }
        }
    }

    foreach ($change in $write) {
        [IO.Directory]::CreateDirectory((Split-Path -Parent $change.Target)) | Out-Null
        [IO.Compression.ZipFileExtensions]::ExtractToFile($change.Entry, $change.Target, $true)
        if ((Get-FileHash -LiteralPath $change.Target -Algorithm SHA256).Hash -ne $change.Hash) {
            throw "Written file verification failed: $($change.Target)"
        }
    }
    foreach ($target in $remove) {
        [IO.File]::Delete($target)
        $folder = Split-Path -Parent $target
        if (-not (Get-ChildItem -LiteralPath $folder -Force)) {
            [IO.Directory]::Delete($folder, $false)
        }
    }

    $pages = Join-Path $projectRoot 'Instacart_Retail_Intelligence.Report/definition/pages'
    $navigation = Get-Content -LiteralPath (Join-Path $pages 'pages.json') -Raw | ConvertFrom-Json
    foreach ($id in $navigation.pageOrder) {
        $page = Get-Content -LiteralPath (Join-Path $pages "$id/page.json") -Raw | ConvertFrom-Json
        Write-Output $page.displayName
    }
    Write-Output "Applied $($write.Count) file writes and $($remove.Count) visual removals."
} finally {
    $archive.Dispose()
}
