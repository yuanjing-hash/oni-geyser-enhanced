param(
    [Parameter(Mandatory = $true)]
    [string] $OutputDirectory
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

function Read-Catalog([string] $Path) {
    $rows = foreach ($line in Get-Content -LiteralPath $Path -Encoding UTF8) {
        if ($line -notmatch '^\|\s*\d+\s*\|') { continue }
        $columns = $line.Trim('|').Split('|').Trim()
        [pscustomobject] @{
            Number = [int] $columns[0]
            Name = $columns[1]
            Output = $columns[2]
            Temperature = $columns[3].Replace('−', '-')
            Category = $columns[4]
            Id = $columns[-1].Trim('`')
        }
    }
    return $rows
}

$chinese = @(Read-Catalog (Join-Path $PSScriptRoot 'GEYSERS.md'))
$english = @(Read-Catalog (Join-Path $PSScriptRoot 'GEYSERS.en.md'))
if ($chinese.Count -ne 70 -or $english.Count -ne $chinese.Count) {
    throw 'The bilingual catalog must have 70 matching entries.'
}
$entries = for ($index = 0; $index -lt $english.Count; $index++) {
    $zh = $chinese[$index]
    $en = $english[$index]
    if ($zh.Id -cne $en.Id -or $zh.Number -ne ($index + 1) -or $en.Number -ne $zh.Number) {
        throw "Catalog mismatch at row $($index + 1)."
    }
    [pscustomobject] @{ Number = $zh.Number; Zh = $zh; En = $en }
}

$sections = @(
    @{ File = '01-gas-vents'; Zh = '气体喷孔'; En = 'Gas vents'; Accent = '#9dd9cd'
       Rows = @($entries | Where-Object { $_.Number -le 57 -and $_.En.Category -eq 'Gas vent' }); Count = 12 }
    @{ File = '02-liquid-sources'; Zh = '液体泉'; En = 'Liquid sources'; Accent = '#9dcfff'
       Rows = @($entries | Where-Object { $_.Number -le 57 -and $_.En.Category -eq 'Liquid source' }); Count = 21 }
    @{ File = '03-volcanoes'; Zh = '火山'; En = 'Volcanoes'; Accent = '#ffc18e'
       Rows = @($entries | Where-Object { $_.Number -le 57 -and $_.En.Category -eq 'Volcano' }); Count = 21 }
    @{ File = '04-oil-well-reservoirs'; Zh = '油井储石'; En = 'Oil-well reservoirs'; Accent = '#edd7a8'
       Rows = @($entries | Where-Object { $_.Number -in (58..68) }); Count = 11 }
    @{ File = '05-food-and-aquatic'; Zh = '食材泉与海洋地质'; En = 'Food geysers and aquatic features'; Accent = '#d7b8fa'
       Rows = @($entries | Where-Object { $_.Number -in 53, 54, 55, 69, 70 }); Count = 5 }
)
$cardIds = @($sections | ForEach-Object { $_.Rows | ForEach-Object { $_.En.Id } })
if ($cardIds.Count -ne 70 -or @($cardIds | Sort-Object -Unique).Count -ne 70) {
    throw 'The card groups must cover every catalog entry exactly once.'
}

function New-Brush([string] $Hex) {
    return [System.Drawing.SolidBrush]::new([System.Drawing.ColorTranslator]::FromHtml($Hex))
}

$main = New-Brush '#f7f5fa'
$sub = New-Brush '#c4c6d9'
$dark = New-Brush '#181c2c'
$rowA = New-Brush '#242a3e'
$rowB = New-Brush '#202638'
$line = New-Brush '#3b425b'
$zhTitle = [System.Drawing.Font]::new('Microsoft YaHei', 66, 'Bold', 'Pixel')
$zhName = [System.Drawing.Font]::new('Microsoft YaHei', 30, 'Bold', 'Pixel')
$zhSmall = [System.Drawing.Font]::new('Microsoft YaHei', 21, 'Regular', 'Pixel')
$enTitle = [System.Drawing.Font]::new('Segoe UI', 34, 'Bold', 'Pixel')
$enName = [System.Drawing.Font]::new('Segoe UI', 30, 'Bold', 'Pixel')
$enSmall = [System.Drawing.Font]::new('Segoe UI', 22, 'Regular', 'Pixel')
$number = [System.Drawing.Font]::new('Segoe UI', 26, 'Bold', 'Pixel')

function Write-Label($Canvas, [string] $Text, $Font, $Brush, [int] $X, [int] $Y, [int] $MaxWidth) {
    if ($Canvas.MeasureString($Text, $Font).Width -gt $MaxWidth) {
        throw "Label exceeds its column width: $Text"
    }
    $Canvas.DrawString($Text, $Font, $Brush, [single] $X, [single] $Y)
}

[void] (New-Item -ItemType Directory -Path $OutputDirectory -Force)
$width = 1600
$rowHeight = 75
$top = 285
for ($index = 0; $index -lt $sections.Count; $index++) {
    $section = $sections[$index]
    if ($section.Rows.Count -ne $section.Count) { throw "Unexpected number of rows for $($section.En)." }
    $height = $top + $rowHeight * $section.Rows.Count + 111
    $bitmap = [System.Drawing.Bitmap]::new($width, $height)
    $canvas = [System.Drawing.Graphics]::FromImage($bitmap)
    $accent = New-Brush $section.Accent
    try {
        $canvas.TextRenderingHint = 'AntiAliasGridFit'
        $canvas.FillRectangle($dark, 0, 0, $width, $height)
        $canvas.FillRectangle($accent, 58, 50, 8, 159)
        Write-Label $canvas '自定义间歇泉 · 模型修改增强版 / Customize Geyser Enhanced' $zhSmall $sub 85 43 1120
        Write-Label $canvas $section.Zh $zhTitle $main 81 76 1110
        Write-Label $canvas $section.En $enTitle $accent 85 169 1110
        Write-Label $canvas ('{0:00} / {1:00}' -f ($index + 1), $sections.Count) $number $accent 1425 57 112
        Write-Label $canvas "$($section.Count) / 70" $enSmall $sub 1425 102 112
        $canvas.FillRectangle($line, 59, 224, 1482, 1)
        Write-Label $canvas 'NO.' $enSmall $sub 78 244 100
        Write-Label $canvas '中文名称 / 产物' $zhSmall $sub 158 243 470
        Write-Label $canvas 'English name / Output' $enSmall $sub 633 244 630
        Write-Label $canvas '出料温度 / Temp.' $zhSmall $sub 1332 243 200

        for ($rowIndex = 0; $rowIndex -lt $section.Rows.Count; $rowIndex++) {
            $entry = $section.Rows[$rowIndex]
            $y = $top + $rowIndex * $rowHeight
            $rowBrush = @($rowA, $rowB)[$rowIndex % 2]
            $canvas.FillRectangle($rowBrush, 59, $y, 1482, $rowHeight)
            $zhProduct = $entry.Zh.Output
            $enProduct = $entry.En.Output
            $temperature = $entry.En.Temperature + ' °C'
            if ($entry.Number -in (58..68)) {
                $zhProduct += '  ·  卸压 ' + $entry.Zh.Category
                $enProduct += '  ·  Pressure gas: ' + $entry.En.Category
            }
            if ($entry.Number -in 58, 69) { $temperature = '原版 / Stock' }
            if ($entry.Number -eq 69) {
                $zhProduct = '吸水、蓄水、吐水  ·  需海洋行星包'
                $enProduct = 'Intake, storage and discharge  ·  Aquatic Planet Pack'
            }
            if ($entry.Number -eq 70) {
                $zhProduct = '天然气、硫磺累积  ·  需海洋行星包'
                $enProduct = 'Natural Gas, sulfur buildup  ·  Aquatic Planet Pack'
                $temperature = '100 °C (Gas)'
            }
            Write-Label $canvas ('{0:00}' -f $entry.Number) $number $accent 78 ($y + 22) 70
            Write-Label $canvas $entry.Zh.Name $zhName $main 158 ($y + 5) 470
            Write-Label $canvas $zhProduct $zhSmall $sub 161 ($y + 42) 465
            Write-Label $canvas $entry.En.Name $enName $main 631 ($y + 5) 675
            Write-Label $canvas $enProduct $enSmall $sub 633 ($y + 43) 675
            Write-Label $canvas $temperature $zhSmall $main 1332 ($y + 24) 203
        }

        $footer = $top + $rowHeight * $section.Rows.Count
        $canvas.FillRectangle($line, 59, ($footer + 19), 1482, 1)
        Write-Label $canvas '手动改造清单 · 68 种常规类型 + 潮汐泉与热气裂缝（海洋行星包）' $zhSmall $sub 63 ($footer + 33) 1360
        Write-Label $canvas 'Manual conversion catalog · 68 regular types + Tidal Spring and Thermal Gas Fissure (Aquatic Planet Pack)' $enSmall $sub 64 ($footer + 65) 1360
        $canvas.Flush()
        $bitmap.Save((Join-Path $OutputDirectory ($section.File + '.png')), [System.Drawing.Imaging.ImageFormat]::Png)
        Write-Output "$($section.File): $($section.Count) entries; $width x $height"
    } finally {
        $accent.Dispose()
        $canvas.Dispose()
        $bitmap.Dispose()
    }
}
foreach ($resource in @($main, $sub, $dark, $rowA, $rowB, $line, $zhTitle, $zhName, $zhSmall, $enTitle, $enName, $enSmall, $number)) {
    $resource.Dispose()
}
