import "pe"

rule Suspicious_Process_Injection_APIs
{
    meta:
        description = "Imports a combination of APIs commonly used together for remote process injection"
        category = "process_manipulation"
        severity = "high"
        mitre_technique = "T1055"

    condition:
        uint16(0) == 0x5A4D and  // "MZ" - valid PE
        pe.imports("kernel32.dll", "VirtualAllocEx") and
        pe.imports("kernel32.dll", "WriteProcessMemory") and
        (pe.imports("kernel32.dll", "CreateRemoteThread") or pe.imports("ntdll.dll", "NtCreateThreadEx"))
}
