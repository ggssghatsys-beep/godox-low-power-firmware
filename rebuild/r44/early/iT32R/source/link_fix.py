"""R Link fix. Preserve independently applicable changes that cancel each other."""


def fix(source: str) -> str:
    before = """    if (nxt == LINK_RESET->original[g] && (!is_ttl || nxt_rem == 0))
        LINK_RESET->changed &= ~bit;"""
    after = """    /* All and Select can cancel at the output. Apply still needs the
       original while there is a separate Select contribution to this group. */
    int separate_select = (LINK_RESET->base_valid & bit) &&
        (nxt != LINK_RESET->base_raw[g] ||
         (is_ttl && nxt_rem != link_ttl_rem_get_from(LINK_RESET->base_ttl_rem, g)));
    if (nxt == LINK_RESET->original[g] && (!is_ttl || nxt_rem == 0) && !separate_select)
        LINK_RESET->changed &= ~bit;"""
    if source.count(before) != 1:
        raise ValueError("Unexpected Link commit implementation")
    return source.replace(before, after)
