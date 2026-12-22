/*******************************************************
 * @file gnss_ubx.h
 * @brief u-blox UBX framing for the NEO-M9N (TCAN-49): a bounded resynchronising frame parser, a frame and UBX-CFG-VALSET builder, and the
 *        UBX-NAV-PVT to gi_gnss_epoch conversion. Pure C, no hardware, no allocation.
 *
 * Source for every layout and number below: u-blox M9 SPG 4.04 interface description UBX-21022436 R02 (local copy, not committed), page numbers in
 * the comments. Nothing here is tested against a real receiver [unverified]: the tests use hand-built frames.
 *******************************************************/
#ifndef GNSS_UBX_H
#define GNSS_UBX_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "trackcan_gpsimu.h"

/* Frame: B5 62 | class | id | len (U2 LE) | payload | CK_A CK_B (UBX-21022436 section 3.2, p.45). The checksum is 8-bit Fletcher over class..payload (3.4). */
#define UBX_SYNC1 0xB5u
#define UBX_SYNC2 0x62u
#define UBX_HEADER_LEN 6u
#define UBX_OVERHEAD 8u /* header + 2 checksum bytes */
/* Largest payload kept: NAV-PVT is 92 bytes (p.141), TIM-TP 16 (p.163). Longer frames (never requested) are dropped and counted. */
#define UBX_PAYLOAD_MAX 96u
#define UBX_FRAME_MAX (UBX_OVERHEAD + UBX_PAYLOAD_MAX)

#define UBX_CLS_NAV 0x01u
#define UBX_ID_NAV_PVT 0x07u /* p.141, payload 92 */
#define UBX_CLS_ACK 0x05u
#define UBX_ID_ACK_NAK 0x00u /* payload: class, id of the rejected message */
#define UBX_ID_ACK_ACK 0x01u
#define UBX_CLS_CFG 0x06u
#define UBX_ID_CFG_VALSET 0x8Au /* p.89 (version 0) */
#define UBX_CLS_TIM 0x0Du
#define UBX_ID_TIM_TP 0x01u /* p.163, payload 16 */
#define UBX_NAV_PVT_LEN 92u

/* Configuration keys (key ID bits 30..28 = value size: 1 = one bit stored in a byte, 2 = 1 byte, 3 = 2 bytes, 4 = 4 bytes, p.192). Values from the
 * key tables of UBX-21022436 (CFG-MSGOUT, CFG-RATE, CFG-UART1OUTPROT tables). */
#define UBX_KEY_RATE_MEAS 0x30210001u        /* U2, ms */
#define UBX_KEY_RATE_NAV 0x30210002u         /* U2, measurements per navigation solution */
#define UBX_KEY_MSGOUT_NAV_PVT_UART1 0x20910007u /* U1: output every Nth navigation solution, 0 = off */
#define UBX_KEY_MSGOUT_TIM_TP_UART1 0x2091017eu  /* U1 (0x2091017f is UART2: easy to get wrong) */
#define UBX_KEY_UART1OUTPROT_UBX 0x10740001u  /* L */
#define UBX_KEY_UART1OUTPROT_NMEA 0x10740002u /* L */
#define UBX_LAYER_RAM 0x01u /* configuration is lost at power-off: re-sent at every start */

struct ubx_frame {
	uint8_t cls, id;
	uint16_t len;
	const uint8_t *payload; /* valid only during the callback */
};

typedef void (*ubx_frame_fn)(void *ctx, const struct ubx_frame *f);

/* Bounded scan parser: one buffer of at most one frame, so memory is fixed whatever the input. */
struct ubx_parser {
	uint8_t buf[UBX_FRAME_MAX];
	uint16_t n; /* bytes held, starting with B5 62 once synchronised */
	uint32_t frames;       /* valid frames delivered */
	uint32_t bad_checksum; /* a B5 62 header whose checksum failed (a false sync inside other data, or corruption) */
	uint32_t too_long;     /* a header whose length exceeds UBX_PAYLOAD_MAX: not kept */
	uint32_t skipped;      /* bytes thrown away while looking for B5 62 */
};

void ubx_parser_init(struct ubx_parser *p);
/* Feeds bytes; calls cb once per complete valid frame, in order. A bad frame is skipped ONE byte at a time, so a real frame hidden inside a false one is
 * still found. Returns the number of frames delivered. */
size_t ubx_parser_feed(struct ubx_parser *p, const uint8_t *data, size_t n, ubx_frame_fn cb, void *ctx);

void ubx_checksum(const uint8_t *data, size_t n, uint8_t *ck_a, uint8_t *ck_b);
/* Builds a complete frame. Returns its length, or 0 when it does not fit in cap or the payload is over 0xFFFF. */
size_t ubx_build(uint8_t *out, size_t cap, uint8_t cls, uint8_t id, const uint8_t *payload, size_t len);

struct ubx_cfg_item {
	uint32_t key;
	uint32_t value;
};
/* UBX-CFG-VALSET version 0 (applied at once, p.89): version 0, layers, 2 reserved bytes, then key (U4 LE) and value (size from the key) per item. Max 64 items. */
size_t ubx_build_valset(uint8_t *out, size_t cap, uint8_t layers, const struct ubx_cfg_item *items, size_t n);
/* The one VALSET this firmware sends at start: NMEA off, UBX on, measurement every meas_ms with one solution per measurement,
 * NAV-PVT every solution and TIM-TP every tim_tp_every solutions (10 at 10 Hz = 1 Hz, the manual's recommended TIM-TP rate; whether the receiver keeps the pulse
 * consistent at that setting is [unverified] until bench B2). */
size_t ubx_build_gnss_config(uint8_t *out, size_t cap, uint16_t meas_ms, uint8_t tim_tp_every);

/* UBX-NAV-PVT payload (92 bytes) to an epoch. Sets everything except nav_seq, clock_epoch, time_anchored, nav_time_valid and nav_time_us, which the caller
 * owns (they come from the PPS time base). False for a wrong length. Rules (each is a design decision, see the .c): invalid values get their flag cleared. */
#define GNSS_COURSE_MIN_SPEED_MM_S 500 /* [unverified] below 0.5 m/s the course is sent invalid; a design allowance, to be set from bench data */
bool ubx_nav_pvt_to_epoch(const uint8_t *payload, size_t len, struct gi_gnss_epoch *e);
/* Days since 1970-01-01 of a civil date (proleptic Gregorian). */
int64_t ubx_days_from_civil(int year, unsigned month, unsigned day);

#endif /* GNSS_UBX_H */
