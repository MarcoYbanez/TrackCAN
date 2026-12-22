/*******************************************************
 * @file spsc_ring.h
 * @brief Bounded single-producer single-consumer ring of fixed-size items, with an overflow counter (TCAN-49).
 *
 * The producer (an ISR or the sensor thread) never blocks and never waits for the consumer (the SD logger thread): when the ring is full the
 * NEWEST item is dropped and `overflow` is counted, so a stalled SD card costs a counted gap, never a stalled sensor read and never a silent loss.
 * No allocation: the caller owns the storage. Portable C11, host tested. One producer and one consumer only (an ISR and a thread is fine on one core).
 *******************************************************/
#ifndef SPSC_RING_H
#define SPSC_RING_H

#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

struct spsc_ring {
	uint8_t *buf;
	uint32_t item_size;
	uint32_t cap; /* items, a power of two */
	atomic_uint head; /* free-running, written by the producer only */
	atomic_uint tail; /* free-running, written by the consumer only */
	atomic_uint overflow; /* items dropped because the ring was full (wraps at 2^32) */
	atomic_uint high_water; /* most items ever queued (producer side) */
};

/* False (ring unusable) when cap is not a power of two, or cap or item_size is 0. storage must hold cap * item_size bytes. */
bool spsc_init(struct spsc_ring *r, void *storage, uint32_t item_size, uint32_t cap);
/* Producer. Copies one item in. False, and overflow + 1, when the ring is full. */
bool spsc_push(struct spsc_ring *r, const void *item);
/* Consumer. Copies one item out. False when empty. */
bool spsc_pop(struct spsc_ring *r, void *item);
uint32_t spsc_count(const struct spsc_ring *r);
uint32_t spsc_overflow(const struct spsc_ring *r);
/* Consumer: the overflow count since the last call (for a log marker), so a drop is reported once. */
uint32_t spsc_overflow_take(struct spsc_ring *r, uint32_t *reported);

#endif /* SPSC_RING_H */
