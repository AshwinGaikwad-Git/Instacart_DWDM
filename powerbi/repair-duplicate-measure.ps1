$ErrorActionPreference = 'Stop'
if (Get-Process -Name PBIDesktop -ErrorAction SilentlyContinue) {
    throw 'Close Power BI Desktop before applying the duplicate-measure repair.'
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$root = Join-Path $PSScriptRoot 'RetailOverview'
$archive = [IO.Compression.ZipFile]::OpenRead((Join-Path $PSScriptRoot 'duplicate-measure-repair.zip'))
$paths = @(
    'Instacart_Retail_Intelligence.SemanticModel/definition/tables/Customer Intelligence Customers.tmdl',
    'Instacart_Retail_Intelligence.Report/definition/pages/f46556f667614abad82b/visuals/9489a9b233b65e9eb033/visual.json'
)
try {
    $reader = New-Object IO.StreamReader($archive.GetEntry('manifest.json').Open())
    try { $manifest = $reader.ReadToEnd() | ConvertFrom-Json }
    finally { $reader.Dispose() }

    $pending = @()
    foreach ($relative in $paths) {
        $target = Join-Path $root $relative
        $hashes = $manifest.PSObject.Properties[$relative].Value
        $entry = $archive.GetEntry($relative)
        $stream = $entry.Open()
        try { $packageHash = (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash }
        finally { $stream.Dispose() }
        if ($packageHash -ne $hashes.after) { throw "Repair package checksum failed: $relative" }
        $currentHash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
        if ($currentHash -eq $hashes.after) { continue }
        if ($currentHash -ne $hashes.before) { throw "The file changed since diagnosis: $target" }
        $file = [IO.File]::Open($target, 'Open', 'ReadWrite', 'None')
        $file.Dispose()
        $pending += [pscustomobject]@{ Target = $target; Entry = $entry; Hash = $hashes.after }
    }

    foreach ($change in $pending) {
        [IO.Compression.ZipFileExtensions]::ExtractToFile($change.Entry, $change.Target, $true)
        if ((Get-FileHash -LiteralPath $change.Target -Algorithm SHA256).Hash -ne $change.Hash) {
            throw "Written file verification failed: $($change.Target)"
        }
    }
    Write-Output "Duplicate-measure repair applied. Updated $($pending.Count) files."
} finally {
    $archive.Dispose()
}
