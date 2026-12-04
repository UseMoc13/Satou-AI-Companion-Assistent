[CmdletBinding()]
param([string]$IconPath)

$ErrorActionPreference = 'Stop'

function Convert-PngToIco([string]$source, [string]$destination) {
    Add-Type -AssemblyName System.Drawing
    $image = [System.Drawing.Image]::FromFile($source)
    $frames = @()
    try {
        foreach ($size in @(16, 32, 48, 64, 128)) {
            $bitmap = [System.Drawing.Bitmap]::new($size, $size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
            $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
            $stream = [System.IO.MemoryStream]::new()
            try {
                $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
                $ratio = [Math]::Min($size / $image.Width, $size / $image.Height)
                $width = [int][Math]::Max(1, [Math]::Round($image.Width * $ratio))
                $height = [int][Math]::Max(1, [Math]::Round($image.Height * $ratio))
                $rect = [System.Drawing.Rectangle]::new(
                    [int][Math]::Floor(($size - $width) / 2), [int][Math]::Floor(($size - $height) / 2), $width, $height)
                $graphics.DrawImage($image, $rect)
                $bitmap.Save($stream, [System.Drawing.Imaging.ImageFormat]::Png)
                $frames += @{Size = $size; Data = $stream.ToArray()}
            }
            finally {
                $stream.Dispose()
                $graphics.Dispose()
                $bitmap.Dispose()
            }
        }
    }
    finally { $image.Dispose() }

    $writer = [System.IO.BinaryWriter]::new([System.IO.File]::Create($destination))
    try {
        $writer.Write([uint16]0)
        $writer.Write([uint16]1)
        $writer.Write([uint16]$frames.Count)
        $offset = 6 + 16 * $frames.Count
        foreach ($frame in $frames) {
            $writer.Write([byte]$frame.Size)
            $writer.Write([byte]$frame.Size)
            $writer.Write([uint16]0)
            $writer.Write([uint16]1)
            $writer.Write([uint16]32)
            $writer.Write([uint32]$frame.Data.Length)
            $writer.Write([uint32]$offset)
            $offset += $frame.Data.Length
        }
        foreach ($frame in $frames) { $writer.Write([byte[]]$frame.Data) }
    }
    finally { $writer.Dispose() }
}

$root = $PSScriptRoot
$desktop = Join-Path $root 'apps\satou-desktop\Satou.Desktop.csproj'
$launcher = Join-Path $root 'apps\capri-launcher\Capri.csproj'
$output = Join-Path $root 'workspace\capri-launcher'
$oldIcon = $env:CAPRI_BUILD_ICON
try {
    if ($IconPath) {
        $icon = Get-Item -LiteralPath $IconPath
        if ($icon.PSIsContainer -or $icon.Extension -notin @('.ico', '.png')) {
            throw 'Pilih file ikon .ico atau gambar .png.'
        }
        if ($icon.Extension -eq '.png') {
            [void][System.IO.Directory]::CreateDirectory($output)
            $env:CAPRI_BUILD_ICON = Join-Path $output 'Capri-build.ico'
            Convert-PngToIco $icon.FullName $env:CAPRI_BUILD_ICON
        }
        else { $env:CAPRI_BUILD_ICON = $icon.FullName }
    }
    else {
        Remove-Item Env:CAPRI_BUILD_ICON -ErrorAction SilentlyContinue
    }
    & dotnet build $desktop -c Debug --nologo
    if ($LASTEXITCODE -ne 0) { throw 'Build desktop Capri gagal.' }
    & dotnet publish $launcher -c Release --nologo -o $output
    if ($LASTEXITCODE -ne 0) { throw 'Build Capri.exe gagal.' }
    Write-Host "Buka $(Join-Path $output 'Capri.exe')"
}
finally {
    if ($null -eq $oldIcon) {
        Remove-Item Env:CAPRI_BUILD_ICON -ErrorAction SilentlyContinue
    }
    else { $env:CAPRI_BUILD_ICON = $oldIcon }
}
