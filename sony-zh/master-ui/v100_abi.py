"""Native Multi TEST tails from the pinned V100 parents.

TEST is the file offset of the sync BL. The local flag literal is loaded
at +10. IT EQ / BL at +32/+34 targets the original strobe driver. KEEP is
the native continuation byte used by that driver's timer on each mount.
"""
TEST = dict(C=0x869A, F=0x9206, N=0x840A, O=0x85B2, S=0x91FE)
LOCAL = dict(C=0x2000058B, F=0x2000053C, N=0x2000054A, O=0x20000586, S=0x2000058C)
STROBE = dict(C=0x801D2B4, F=0x801D398, N=0x801C9B4, O=0x801C90C, S=0x801D4EC)
KEEP = dict(C=0x20000537, F=0x200004E8, N=0x200004F8, O=0x20000532, S=0x20000538)
SCROLL_BY = dict(C=0x3DD44, N=0x3D570, S=0x3DE90, F=0x3DE20, O=0x3D324)
INVALID = dict(S=0x34D10, F=0x34CA0, C=0x34BC4, N=0x343F0, O=0x341A4)
