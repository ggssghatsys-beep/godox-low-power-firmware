"""Extend just the R Link 40-byte preset capture and recall functions.

Bytes 33..35: little-endian 17-bit lamp switch mask (r2_mask order).
Byte 36: power=1, zoom=2, modeling light=4. Bytes 37..38 stay zero.
Existing V2 records with an all-zero suffix restore power and zoom.
Existing V1 records retain their own layout and power-only behavior.
"""


def _indent(block):
    return ''.join(('    ' if line.strip() else '') + line
                   for line in block.splitlines(keepends=True))


def patch(c):
    """Patch generated C before compiling it with the R2 settings helpers."""
    start = c.index('static void preset_do_save(')
    middle = c.index('static void preset_do_apply(', start)
    end = c.index('uint32_t preset_handler(', middle)
    save = c[start:middle]
    apply = c[middle:end]
    if 'r2_fields(' in save or 'r2_apply(' in apply:
        raise ValueError('Preset extension already installed')

    # Preserve overwrite confirmation, journal version, checksum and magic.
    power = save.index('    unsigned mount = MEM8(RAM_MOUNT_IDX);')
    zoom = save.index('    for (unsigned i = 0; i < 16U; ++i) {', power)
    magic = save.index('    buf[39U] = PRESET_VALID_MAGIC;', zoom)
    save = (save[:power] + '''    unsigned fields = r2_fields() & 7U;
    if (!fields) fields = 3U;
    if (fields & 1U) {
''' + _indent(save[power:zoom].rstrip() + '\n') + '''    }
    if (fields & 2U) {
''' + _indent(save[zoom:magic]) + '''    }
    if (fields & 4U) {
        unsigned lamps = r2_mask() & 0x1FFFFU;
        buf[33U] = (uint8_t)lamps;
        buf[34U] = (uint8_t)(lamps >> 8U);
        buf[35U] = (uint8_t)(lamps >> 16U);
    }
    buf[36U] = (uint8_t)fields;
''' + save[magic:])

    # Read the stored selection, not the current settings dialog. Do all
    # validation before any write. Legacy triples overlap the new suffix.
    decl = apply.index('    uint32_t mode_bits = 0;')
    val = apply.index('        /* v2 validation */', decl)
    pcheck = apply.index('        for (unsigned i = 0; i < 5U; ++i) {', val)
    reserved = apply.index('        for (unsigned i = 33U; i < 39U; ++i) {', pcheck)
    zcheck = apply.index('        for (unsigned i = 0; i < 16U; ++i) {', reserved)
    val_end = apply.index('\n    }\n', zcheck)
    put_power = apply.index('    /* Both record formats', val_end)
    legacy_sync = apply.index('    if (!is_v2) {', put_power)
    put_zoom = apply.index('    /* Restore all 16 zoom selections', legacy_sync)
    sync = apply.index('    if (STATE->page == ZOOM)', put_zoom)
    if apply[sync:].strip().splitlines()[-2].strip() != 'preset_sync_radio(base);':
        raise ValueError('Unexpected preset apply epilogue')
    apply = (apply[:decl] + '''    unsigned fields = 1U;
    unsigned lamps = 0U;
''' + apply[decl:val] + '''        fields = rec[36U] ? rec[36U] : 3U;
        lamps = (unsigned)rec[33U] | ((unsigned)rec[34U] << 8U) |
                ((unsigned)rec[35U] << 16U);
        if (fields > 7U || lamps > 0x1FFFFU || rec[37U] || rec[38U]) return;
        if (!(fields & 4U) && lamps) return;
        if (fields & 1U) {
''' + _indent(apply[pcheck:reserved]) + '''        }
        if (fields & 2U) {
''' + _indent(apply[zcheck:val_end].rstrip() + '\n') + '''        }
    }

    if (fields & 1U) {
''' + _indent(apply[put_power:legacy_sync].rstrip() + '\n') + '''    }
    if (fields & 2U) {
''' + _indent(apply[put_zoom:sync]) + '''    }
    if (fields & 4U) r2_apply(lamps);
    if (!is_v2) {
        preset_sync_radio(base);
        return;
    }
    if (STATE->page == ZOOM) zoom_refresh_view();
    else if (STATE->screen) invalidate(STATE->screen);
    if (fields & 1U) preset_sync_radio(base);
}

''')
    return c[:start] + save + apply + c[end:]
