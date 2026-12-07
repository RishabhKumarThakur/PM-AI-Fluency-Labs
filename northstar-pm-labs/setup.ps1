#!/usr/bin/env pwsh
# Copyright (c) Microsoft Corporation.
# SPDX-License-Identifier: MIT

<#
.SYNOPSIS
    Configures the Northstar PM AI Fluency Labs Python environment and pair .env settings.
.DESCRIPTION
    Creates or updates .env with an isolated PAIR_ID and AZURE_SEARCH_INDEX_NAME, provisions
    a local Python virtual environment, and verifies Azure CLI authentication when running in
    live Azure mode (or activates zero-setup Offline Sandbox Mode automatically).
.PARAMETER PairId
    Pair identifier used to isolate Azure AI Search indexes and output artifacts.
.PARAMETER Mode
    Execution backend: 'auto' (preserves .env or detects Azure login), 'azure', or 'sandbox'.
.PARAMETER OpenAiEndpoint
    Optional Azure OpenAI endpoint override written to .env.
.PARAMETER OpenAiModel
    Optional Azure OpenAI deployment name override written to .env.
.PARAMETER SearchEndpoint
    Optional Azure AI Search endpoint override written to .env.
.EXAMPLE
    . .\setup.ps1 -PairId "pair-01"
.EXAMPLE
    . .\setup.ps1 -PairId "pair-02" -Mode sandbox
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [string]$PairId = "pair-01",

    [Parameter(Mandatory = $false)]
    [ValidateSet("auto", "azure", "sandbox")]
    [string]$Mode = "auto",

    [Parameter(Mandatory = $false)]
    [string]$OpenAiEndpoint = "",

    [Parameter(Mandatory = $false)]
    [string]$OpenAiModel = "",

    [Parameter(Mandatory = $false)]
    [string]$SearchEndpoint = ""
)

$ErrorActionPreference = "Stop"

#region Helpers

function Get-DotEnvMap {
    <#
    .SYNOPSIS
        Reads key-value pairs from a dotenv file.
    .OUTPUTS
        [hashtable]
    #>
    [CmdletBinding()]
    [OutputType([hashtable])]
    param(
        [Parameter(Mandatory = $true)]
        [string]$FilePath
    )
    $Map = @{}
    if (Test-Path -LiteralPath $FilePath) {
        foreach ($RawLine in (Get-Content -LiteralPath $FilePath -Encoding UTF8)) {
            $Line = $RawLine.Trim()
            if (-not $Line -or $Line.StartsWith("#") -or (-not $Line.Contains("="))) { continue }
            $Parts = $Line.Split("=", 2)
            $Key = $Parts[0].Trim()
            $Val = $Parts[1].Trim().Trim('"').Trim("'")
            $Map[$Key] = $Val
        }
    }
    return $Map
}

#endregion Helpers

#region Main Execution

$CleanPair = ($PairId.Trim().ToLower() -replace '[^a-z0-9-]', '-' -replace '-+', '-').Trim('-')
if (-not $CleanPair) { $CleanPair = "pair-01" }

$EnvPath = Join-Path $PSScriptRoot ".env"
$ExamplePath = Join-Path $PSScriptRoot ".env.example"
$Existing = if (Test-Path -LiteralPath $EnvPath) {
    Get-DotEnvMap -FilePath $EnvPath
} else {
    Get-DotEnvMap -FilePath $ExamplePath
}

$ResolvedOpenAi = if ($OpenAiEndpoint) { $OpenAiEndpoint } elseif ($Existing["AZURE_OPENAI_ENDPOINT"]) { $Existing["AZURE_OPENAI_ENDPOINT"] } else { "https://ai-fluency-pm-ns01.openai.azure.com/" }
$ResolvedModel  = if ($OpenAiModel)    { $OpenAiModel }    elseif ($Existing["AZURE_OPENAI_MODEL"])    { $Existing["AZURE_OPENAI_MODEL"] }    else { "gpt-5.4-mini" }
$ResolvedSearch = if ($SearchEndpoint) { $SearchEndpoint } elseif ($Existing["AZURE_SEARCH_ENDPOINT"]) { $Existing["AZURE_SEARCH_ENDPOINT"] } else { "https://srch-fluency-pm-ns01.search.windows.net" }

$AzAccount = $null
if (Get-Command az -ErrorAction SilentlyContinue) {
    try {
        $AzJson = az account show --query "{sub:name, user:user.name}" -o json 2>$null
        if ($LASTEXITCODE -eq 0 -and $AzJson) {
            $AzAccount = $AzJson | ConvertFrom-Json
        }
    } catch {
        $AzAccount = $null
    }
}

$ResolvedMode = $Mode
if ($ResolvedMode -eq "auto") {
    if ((Test-Path -LiteralPath $EnvPath) -and $Existing["LAB_MODE"] -eq "azure" -and $AzAccount) {
        $ResolvedMode = "azure"
    } elseif ((Test-Path -LiteralPath $EnvPath) -and $Existing["LAB_MODE"] -eq "sandbox") {
        $ResolvedMode = "sandbox"
    } elseif ($AzAccount -and $OpenAiEndpoint) {
        $ResolvedMode = "azure"
    } elseif ($AzAccount -and (Test-Path -LiteralPath $EnvPath) -and $Existing["LAB_MODE"] -eq "azure") {
        $ResolvedMode = "azure"
    } else {
        $ResolvedMode = "sandbox"
    }
}

$EnvContent = @"
# Mode: "sandbox" runs 100% locally; "azure" connects to live Azure OpenAI + Azure AI Search.
LAB_MODE="$ResolvedMode"

AZURE_OPENAI_ENDPOINT="$ResolvedOpenAi"
AZURE_OPENAI_MODEL="$ResolvedModel"

AZURE_SEARCH_ENDPOINT="$ResolvedSearch"
PAIR_ID="$CleanPair"
AZURE_SEARCH_INDEX_NAME="idx-$CleanPair-runbooks"
"@
Set-Content -LiteralPath $EnvPath -Value $EnvContent -Encoding UTF8
Write-Host "[1/3] Updated .env -> PAIR_ID='$CleanPair', INDEX='idx-$CleanPair-runbooks', LAB_MODE='$ResolvedMode'" -ForegroundColor Green

# 2. Provision or activate an isolated Python virtual environment outside OneDrive/cloud-synced folders
$LocalAppData = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { Join-Path $HOME ".cache" }
$VenvDir = Join-Path $LocalAppData "northstar-pm-venv"
$VenvPy  = Join-Path $VenvDir "Scripts\python.exe"
$ReqFile = Join-Path $PSScriptRoot "requirements.txt"

if (-not (Test-Path -LiteralPath $VenvPy)) {
    Write-Host "[2/3] Creating Python virtual environment at $VenvDir..." -ForegroundColor Cyan
    try {
        if (Get-Command uv -ErrorAction SilentlyContinue) {
            uv venv $VenvDir --python 3.11 2>$null
            if (-not (Test-Path -LiteralPath $VenvPy)) {
                uv venv $VenvDir
            }
            uv pip install --python $VenvPy --only-binary :all: -r $ReqFile
        } else {
            python -m venv $VenvDir
            & $VenvPy -m pip install --upgrade pip --quiet
            & $VenvPy -m pip install --only-binary :all: -r $ReqFile
        }
    } catch {
        if ($ResolvedMode -eq "sandbox") {
            Write-Host "[2/3] Package install skipped (Offline Sandbox Mode runs on Python standard library)." -ForegroundColor Yellow
        } else {
            throw
        }
    }
} else {
    Write-Host "[2/3] Virtual environment ready at $VenvDir" -ForegroundColor Green
}

$ActivateScript = Join-Path $VenvDir "Scripts\Activate.ps1"
if (Test-Path -LiteralPath $ActivateScript) {
    . $ActivateScript
}

# 3. Verify Azure CLI authentication when running in live Azure mode
if ($ResolvedMode -eq "azure") {
    if (-not $AzAccount) {
        Write-Host "[3/3] Signing in with Azure CLI..." -ForegroundColor Yellow
        az login | Out-Null
        $AzAccount = az account show --query "{sub:name, user:user.name}" -o json | ConvertFrom-Json
    }
    Write-Host "[3/3] Azure CLI authenticated as $($AzAccount.user) on subscription '$($AzAccount.sub)'" -ForegroundColor Green
} else {
    Write-Host "[3/3] Offline Sandbox Mode active (zero cloud setup required; pass '-Mode azure' for live Azure)." -ForegroundColor Yellow
}

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
Write-Host "`nReady! Run: python -m scripts.check_connection" -ForegroundColor Cyan

#endregion Main Execution
