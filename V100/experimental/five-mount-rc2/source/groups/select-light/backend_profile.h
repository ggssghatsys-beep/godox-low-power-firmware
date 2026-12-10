/* Compile backend.c once per RC1 mount with -DSELECT_LIGHT_MOUNT=67, 70,
 * 78, 79 or 83 (ASCII C/F/N/O/S). All code addresses below include Thumb bit. */
#if SELECT_LIGHT_MOUNT == 'C'
#define ROLE 0x2000038cu
#define CONTROL 0x20000511u
#define A9_BODY 0x08014101u
#define DELAY 0x08024f3du
#define LOCAL_TEST 0x2000058bu
#elif SELECT_LIGHT_MOUNT == 'F'
#define ROLE 0x2000033cu
#define CONTROL 0x200004c3u
#define A9_BODY 0x08014ee5u
#define DELAY 0x08025095u
#define LOCAL_TEST 0x2000053cu
#elif SELECT_LIGHT_MOUNT == 'N'
#define ROLE 0x2000034cu
#define CONTROL 0x200004d3u
#define A9_BODY 0x0801433du
#define DELAY 0x08024761u
#define LOCAL_TEST 0x2000054au
#elif SELECT_LIGHT_MOUNT == 'O'
#define ROLE 0x2000038cu
#define CONTROL 0x2000050du
#define A9_BODY 0x08014441u
#define DELAY 0x0802456du
#define LOCAL_TEST 0x20000586u
#elif SELECT_LIGHT_MOUNT == 'S'
#define ROLE 0x2000038cu
#define CONTROL 0x20000513u
#define A9_BODY 0x08014c5du
#define DELAY 0x08025115u
#define LOCAL_TEST 0x2000058cu
#else
#error Define SELECT_LIGHT_MOUNT to the ASCII value of the target mount
#endif
#define SHIFT (SELECT_LIGHT_MOUNT != 'C')
#define MODE_A (CONTROL + 1 + SHIFT)
#define ENABLE_OFFSET ((SELECT_LIGHT_MOUNT == 'C' || SELECT_LIGHT_MOUNT == 'S') ? 0x42 : 0x40)
