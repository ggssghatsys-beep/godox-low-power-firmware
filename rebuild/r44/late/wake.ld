ENTRY(x5n_general_rise)
x5n_native_close = 0x80071ad;
SECTIONS
{
 .x5n_general 0x80095d0 : { KEEP(*(.x5n_general)) }
 .x5n_general_rejoin : { KEEP(*(.x5n_general_rejoin)) }
 /DISCARD/ : { *(.comment) *(.ARM.attributes) *(.note*) }
}
