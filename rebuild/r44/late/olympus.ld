ENTRY(site_F)
shadow_F = 0x20000474;
shadow_O = 0x20000417;
SECTIONS
{
.site_O 0x8005b36 : { *(.site_O) }
.site_F 0x8005be6 : { *(.site_F) }
.part_O 0x8008f34 : { *(.part_O) }
.part_F 0x8009878 : { *(.part_F) }
}
