#include "alpha_battery.h"
#include "alpha_idle.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    uint8_t p = 77, previous = 0;
    assert(!alpha_battery_estimate(0, &p) && p == 77);
    assert(!alpha_battery_estimate(0xFFF, &p));
    assert(!alpha_battery_estimate(2300, NULL));
    for (uint16_t raw = 0x600; raw < 0xFFF; ++raw) {
        assert(alpha_battery_estimate(raw, &p));
        assert(p >= previous && p <= 100);
        previous = p;
    }
    assert(alpha_battery_estimate(2070, &p) && p == 0);
    assert(alpha_battery_estimate(2508, &p) && p == 100);
    alpha_idle_state_t s = {0};
    assert(!alpha_idle_step(&s, 179999, false, false));
    assert(alpha_idle_step(&s, 180000, false, false));
    assert(!alpha_idle_step(&s, 180001, true, true));
    assert(!alpha_idle_step(&s, 999999, true, false)); /* held key prevents idle */
    assert(!alpha_idle_step(&s, UINT32_MAX - 1000, false, true));
    assert(!alpha_idle_step(&s, 178998, false, false));
    assert(alpha_idle_step(&s, 178999, false, false));
    puts("battery range/monotonicity/invalid input and idle threshold/held-key/wrap/wake passed");
}
