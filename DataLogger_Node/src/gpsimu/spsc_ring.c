#include "spsc_ring.h"

#include <string.h>

bool spsc_init(struct spsc_ring *r, void *storage, uint32_t item_size, uint32_t cap)
{
	if (r == NULL || storage == NULL || item_size == 0u || cap == 0u || (cap & (cap - 1u)) != 0u) {
		return false;
	}
	r->buf = storage;
	r->item_size = item_size;
	r->cap = cap;
	atomic_init(&r->head, 0u);
	atomic_init(&r->tail, 0u);
	atomic_init(&r->overflow, 0u);
	atomic_init(&r->high_water, 0u);
	return true;
}

bool spsc_push(struct spsc_ring *r, const void *item)
{
	uint32_t head = atomic_load_explicit(&r->head, memory_order_relaxed);
	uint32_t tail = atomic_load_explicit(&r->tail, memory_order_acquire);
	uint32_t used = head - tail;

	if (used >= r->cap) {
		atomic_fetch_add_explicit(&r->overflow, 1u, memory_order_relaxed);
		return false;
	}
	memcpy(&r->buf[(head & (r->cap - 1u)) * r->item_size], item, r->item_size);
	atomic_store_explicit(&r->head, head + 1u, memory_order_release);
	if (used + 1u > atomic_load_explicit(&r->high_water, memory_order_relaxed)) {
		atomic_store_explicit(&r->high_water, used + 1u, memory_order_relaxed);
	}
	return true;
}

bool spsc_pop(struct spsc_ring *r, void *item)
{
	uint32_t tail = atomic_load_explicit(&r->tail, memory_order_relaxed);
	uint32_t head = atomic_load_explicit(&r->head, memory_order_acquire);

	if (head == tail) {
		return false;
	}
	memcpy(item, &r->buf[(tail & (r->cap - 1u)) * r->item_size], r->item_size);
	atomic_store_explicit(&r->tail, tail + 1u, memory_order_release);
	return true;
}

uint32_t spsc_count(const struct spsc_ring *r)
{
	return atomic_load_explicit(&r->head, memory_order_acquire) - atomic_load_explicit(&r->tail, memory_order_acquire);
}

uint32_t spsc_overflow(const struct spsc_ring *r)
{
	return atomic_load_explicit(&r->overflow, memory_order_relaxed);
}

uint32_t spsc_overflow_take(struct spsc_ring *r, uint32_t *reported)
{
	uint32_t now = spsc_overflow(r);
	uint32_t delta = now - *reported;

	*reported = now;
	return delta;
}
