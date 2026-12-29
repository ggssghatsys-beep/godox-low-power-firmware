ENTRY(snapshot_program)
SECTIONS { . = 0x0808db00; .text : { *(.text*) } }
journal_program = 0x0809fd09;
storage_commit = 0x0809fe5d;
sr_journal_has_pending = 0x0809ed95;
lv_tick_get = 0x080533fd;
