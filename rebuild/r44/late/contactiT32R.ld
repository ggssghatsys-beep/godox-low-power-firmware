ENTRY(sample)
global_mode = 0x20000afb;
SECTIONS {
 .link_contact 0x8092310 : { *(.text.contact) }
}
