import "math"

rule Suspicious_High_Entropy_Packed_Binary
{
    meta:
        description = "Whole-file entropy is very high, typical of packed, encrypted, or compressed executables"
        category = "packing"
        severity = "medium"
        mitre_technique = "T1027"

    condition:
        filesize > 1KB and
        math.entropy(0, filesize) >= 7.2
}
