ENTRY(site_F)
vectors = 0x8002000;
shadow_F = 0x20000474;
sample_counter = 0x2000011c;
contact = 0x20000146;
global_mode = 0x20000128;
SECTIONS
{
.sample_site 0x8005b34 : { *(.sample_site) }
.site_F 0x8005be6 : { *(.site_F) }
.part_F 0x8009878 : { *(.part_F) }
.sample : { *(.sample) }
}
