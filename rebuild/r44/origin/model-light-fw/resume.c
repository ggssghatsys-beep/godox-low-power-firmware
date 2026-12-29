#include "model.h"

void construct(void);
void touch(void *data);

/* Keep the existing hook entry points. Both level pages now navigate inside
 * scene 11, so the master screen needs no suspended-page touch bookmark. */
void resume_construct(void) { construct(); }
void resume_touch(void *data) { touch(data); }

unsigned resume_menu_key(void) {
    if (session() && !R8(0x20000bdd) && !R8(0x20000bde)) {
        leave();
        FN(0x080a3f50, void (*)(unsigned))(11);
        return 1;
    }
    return FN(0x080a8f70, unsigned (*)(void))();
}
