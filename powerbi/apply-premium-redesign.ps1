$ErrorActionPreference = 'Stop'
if (Get-Process -Name PBIDesktop -ErrorAction SilentlyContinue) {
    throw 'Close Power BI Desktop before applying the redesign.'
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$projectRoot = Join-Path $PSScriptRoot 'RetailOverview'
$archive = [IO.Compression.ZipFile]::OpenRead((Join-Path $PSScriptRoot 'premium-redesign.zip'))
try {
    $reader = New-Object IO.StreamReader($archive.GetEntry('manifest.json').Open())
    try { $manifest = $reader.ReadToEnd() | ConvertFrom-Json } finally { $reader.Dispose() }
    $pending = @()
    foreach ($item in $manifest.baseline.PSObject.Properties) {
        $relative = $item.Name
        if ($relative -notmatch '^Instacart_Retail_Intelligence\.Report/(definition/|StaticResources/RegisteredResources/)') {
            throw "Unexpected report path in package: $relative"
        }
        $target = Join-Path $projectRoot $relative
        $expected = $manifest.updated.PSObject.Properties[$relative].Value
        $entry = $archive.GetEntry($relative)
        $stream = $entry.Open()
        try { $packageHash = (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash } finally { $stream.Dispose() }
        if ($packageHash -ne $expected) { throw "Package checksum failed: $relative" }
        $exists = Test-Path -LiteralPath $target -PathType Leaf
        $current = if ($exists) { (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash }
        if ($current -eq $expected) { continue }
        if ($current -ne $item.Value) { throw "The working project changed since the backup: $target" }
        if ($exists) {
            $file = [IO.File]::Open($target, 'Open', 'ReadWrite', 'None')
            $file.Dispose()
        }
        $pending += [pscustomobject]@{ Target = $target; Entry = $entry; Hash = $expected }
    }

    foreach ($change in $pending) {
        [IO.Directory]::CreateDirectory((Split-Path -Parent $change.Target)) | Out-Null
        [IO.Compression.ZipFileExtensions]::ExtractToFile($change.Entry, $change.Target, $true)
        $writtenHash = (Get-FileHash -LiteralPath $change.Target -Algorithm SHA256).Hash
        if ($writtenHash -ne $change.Hash) { throw "Written file verification failed: $($change.Target)" }
    }

    $pageRoot = Join-Path $projectRoot 'Instacart_Retail_Intelligence.Report/definition/pages'
    $navigation = Get-Content -LiteralPath (Join-Path $pageRoot 'pages.json') -Raw | ConvertFrom-Json
    foreach ($id in $navigation.pageOrder) {
        $page = Get-Content -LiteralPath (Join-Path $pageRoot "$id/page.json") -Raw | ConvertFrom-Json
        Write-Output $page.displayName
    }
    Write-Output "Applied $($pending.Count) report file changes."
} finally {
    $archive.Dispose()
}
