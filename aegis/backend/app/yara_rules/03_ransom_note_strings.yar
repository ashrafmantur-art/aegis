rule Suspicious_Ransom_Note_Strings
{
    meta:
        description = "Contains phrasing typical of ransomware ransom notes / extortion demands"
        category = "ransomware"
        severity = "critical"
        mitre_technique = "T1486"

    strings:
        $s1 = "your files have been encrypted" nocase
        $s2 = "decrypt your files" nocase
        $s3 = "restore your files" nocase
        $s4 = "send bitcoin" nocase
        $s5 = "private key" nocase wide
        $s6 = ".onion" nocase

    condition:
        2 of them
}
