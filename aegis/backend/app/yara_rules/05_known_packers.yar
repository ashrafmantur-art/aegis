import "pe"

rule Known_Packer_Section_Names
{
    meta:
        description = "PE section table contains section names associated with well-known packers/protectors"
        category = "packing"
        severity = "low"
        mitre_technique = "T1027.002"

    condition:
        uint16(0) == 0x5A4D and
        for any i in (0..pe.number_of_sections - 1):
        (
            pe.sections[i].name == "UPX0" or pe.sections[i].name == "UPX1" or
            pe.sections[i].name == ".aspack" or pe.sections[i].name == ".adata" or
            pe.sections[i].name == ".vmp0" or pe.sections[i].name == ".vmp1" or
            pe.sections[i].name == ".themida" or pe.sections[i].name == ".petite"
        )
}
