/* Gr picker_rc2 key_bits/input, adapted to the two row orders. The picker
 * edits the temporary firing mask, never the saved group enable flags. */
static unsigned pick_bits(unsigned k, unsigned choices) {
    if (k == 17)
        return choices;
    return 1u << PICK_ROW(k);
}
static void pick_light(unsigned k, unsigned choices) {
    unsigned bits = pick_bits(k, choices);
    if (!(choices & bits))
        return;
    unsigned old = MEMBERS;
    unsigned mask = k == 17 ? (old == bits ? 0 : bits) : old ^ bits;
#ifdef SELECT_ONLY
    if (SELECT_ONLY) SEL = mask;
    else
#endif
        select_members_mask(mask, choices);
    route_test(old);
}
