rule Suspicious_Script_Downloader_Indicators
{
    meta:
        description = "Script contains common obfuscated-execution / remote-download indicators seen in malicious PowerShell, VBS, and JS droppers"
        category = "dropper"
        severity = "high"
        mitre_technique = "T1105"

    strings:
        $ps_enc = "-EncodedCommand" nocase
        $ps_enc2 = "-enc " nocase
        $ps_iex = "IEX(" nocase
        $ps_iex2 = "Invoke-Expression" nocase
        $ps_download = "DownloadString(" nocase
        $ps_download2 = "DownloadFile(" nocase
        $ps_hidden = "-WindowStyle Hidden" nocase
        $ps_bypass = "-ExecutionPolicy Bypass" nocase
        $wsh_shell = "WScript.Shell" nocase
        $adodb = "ADODB.Stream" nocase

    condition:
        2 of them
}
