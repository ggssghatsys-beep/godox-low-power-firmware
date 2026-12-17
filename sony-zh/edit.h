/* One snapshot and two independent 4-field offsets. Never send a transient
 * intermediate row while applying/reverting an edit. Rows are in wire units. */
typedef struct { uint8_t power, count, hz, zoom; } LinkRow;
typedef struct {
 LinkRow base[LINK_ROWS];
 int8_t delta[2][4];
 uint8_t pane, scope, cursor;
} LinkEdits;
enum { PICK, VALUE, PARAM };
static void zero_edits(void){
 for(unsigned i=0;i<sizeof(LinkEdits);i++) ((uint8_t*)E)[i]=0;
}
static int pending(int scope){
 for(int j=0;j<4;j++) if(E->delta[scope][j])return 1;
 return 0;
}
static int shifted(int scope,unsigned i){return !scope || (MEMBERS>>i&1);}
static LinkRow project(LinkRow a,int8_t *d,unsigned i){
 if(d[0]){
  if(THIRDS){int k=BOUND((a.power*3+5)/10-d[0],6,(CAP*3+5)/10);a.power=(10*k+1)/3;}
  else a.power=BOUND(a.power-d[0],20,CAP);
 }
 a.hz=BOUND(a.hz+d[2],1,100);
 a.count=BOUND(a.count+d[1],1,(int)LIMIT_N(a.power,a.hz));
 if(HAS_ZOOM(i) && d[3])a.zoom=BOUND((a.zoom&15)+d[3],0,9);
 return a;
}
static void redraw_rows(void){
 for(unsigned i=0;i<LINK_ROWS;i++) if(ELIGIBLE>>i&1){
  LinkRow a=project(E->base[i],E->delta[0],i);
  if(shifted(1,i))a=project(a,E->delta[1],i);
  store_row(i,a);
 }
}
static void commit_scope(void){
 unsigned s=E->scope;
 if(!pending(s))return;
 int other=pending(!s);
 for(unsigned i=0;i<LINK_ROWS;i++)if((ELIGIBLE>>i&1)&&shifted(s,i)){
  LinkRow live=read_row(i);
  if(!other||!shifted(!s,i))E->base[i]=live;
  else{
   LinkRow q=project(E->base[i],E->delta[s],i);
   if(!E->delta[!s][0])q.power=live.power;
   if(!E->delta[!s][2])q.hz=live.hz;
   if(!E->delta[!s][3])q.zoom=live.zoom;
   if(!E->delta[!s][1]&&!E->delta[!s][0]&&!E->delta[!s][2])q.count=live.count;
   E->base[i]=q;
  }
 }
 for(int j=0;j<4;j++)E->delta[s][j]=0;
 if(other)redraw_rows();
}
static void undo_edits(void){
 if(!pending(0)&&!pending(1))return;
 for(int s=0;s<2;s++)for(int j=0;j<4;j++)E->delta[s][j]=0;
 redraw_rows();
}
static void select_members(unsigned m){
 m&=ELIGIBLE;
 if(m==MEMBERS)return;
 MEMBERS=m;
 if(!MEMBERS)for(int j=0;j<4;j++)E->delta[1][j]=0;
 if(E->pane==PICK)E->scope=!!MEMBERS;
 redraw_rows();
}
static int enabled_field(void){
 unsigned m=ELIGIBLE & (E->scope?MEMBERS:~0u);
 return EDIT_FIELD==4 ? !!(m&ZOOM_MASK) : !!m;
}
static void offset_edit(int d){
 if(!enabled_field() || E->pane!=VALUE)return;
 int8_t *v=&E->delta[E->scope][EDIT_FIELD-1];
 int span=EDIT_FIELD==4?9:EDIT_FIELD!=1?99:THIRDS?(CAP*3+5)/10-6:CAP-20;
 /* Apply relative movement to live rows. Saturation of one group must not
  * consume the first reverse detent while another group is still moving. */
 int old=*v, next=BOUND(old+d,-span,span);
 int8_t step[4]={0};step[EDIT_FIELD-1]=next-old;
 int moved=0;
 for(unsigned i=0;i<LINK_ROWS;i++)if((ELIGIBLE>>i&1)&&shifted(E->scope,i)){
  LinkRow a=read_row(i),q=project(a,step,i);
  if(EDIT_FIELD==1||EDIT_FIELD==3){
   int old_lim=(int)LIMIT_N(a.power,a.hz), lim=(int)LIMIT_N(q.power,q.hz);
   int c=BOUND(E->base[i].count+E->delta[0][1],1,lim);
   if(shifted(1,i))c=BOUND(c+E->delta[1][1],1,lim);
   q.count=(a.count==old_lim&&lim>old_lim)?BOUND(c,a.count,lim):BOUND(a.count,1,lim);
  }
  if(((uint8_t*)&a)[EDIT_FIELD-1]!=((uint8_t*)&q)[EDIT_FIELD-1])moved=1;
  store_row(i,q);
 }
 if(moved||(old>0&&next<old)||(old<0&&next>old))*v=next;
 if(!*v)redraw_rows();
}
static char *edit_text(char *dst){
 int n=E->delta[E->scope][EDIT_FIELD-1];char*t=dst;*t++=n<0?'-':'+';if(n<0)n=-n;
 if(EDIT_FIELD==1){if(THIRDS)n=(10*n+1)/3;t=decimal(t,n/10);*t++='.';*t++='0'+n%10;*t=0;}
 else decimal(t,n);
 return dst;
}
