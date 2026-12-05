"""Use the original V100 bold wireless group letter and digit fonts."""

from group_font_glyphs import extend_group_font


# F/digits for the sender, A–E for the receiver badge and grid, and the
# receiver grid's F/digit donor. These are native LVGL descriptors.
FONTS = {
    "C": (0x080631b8, 0x0806add0, 0x0806be88, 0x0806a4cc),
    "N": (0x080626b0, 0x0806a2c8, 0x0806b380, 0x080699c4),
    "S": (0x08063134, 0x0806ad4c, 0x0806be04, 0x0806a448),
    "F": (0x080631a4, 0x0806adbc, 0x0806be74, 0x0806a4b8),
    "O": (0x08062460, 0x0806a078, 0x0806b130, 0x08069774),
}


def group_font(image, mount, ui_shift):
    setter = 0x35fac + ui_shift
    assert image.instruction(setter + 4).op_str == "r1, #0x57"
    return FONTS[mount][0], image.addr(setter)


def receiver_fonts(image, mount, ui_shift, *, share_cmap=False):
    donor, badge, grid, grid_donor = FONTS[mount]
    _, setter = group_font(image, mount, ui_shift)
    # Both fallbacks map the same characters to the same glyph IDs.
    cmap_cache = {} if share_cmap else None
    return (extend_group_font(image, badge, donor, "0123456789F", match_letter="D",
                              reuse_bitmap=True, cmap_cache=cmap_cache),
            extend_group_font(image, grid, grid_donor, "0123456789F", bpp=2,
                              f_adjustment=(0.92, 4), match_letter="D", cmap_cache=cmap_cache),
            setter)
