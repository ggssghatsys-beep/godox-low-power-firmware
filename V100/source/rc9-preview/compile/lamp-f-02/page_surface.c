typedef unsigned Obj; extern void bg(Obj,int,int), opacity(Obj,int,int);
void page_surface(Obj panel) {
    bg(panel,0,0);
    opacity(panel,255,0);
}
