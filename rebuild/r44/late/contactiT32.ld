ENTRY(sample)
global_mode = 0x20000af9;
SECTIONS {
 .link_contact 0x8092d38 : { *(.text.contact) }
}
