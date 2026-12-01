/* SPDX-License-Identifier: GPL-2.0-or-later */
#include QMK_KEYBOARD_H
#include "alpha_bluetooth.h"
#ifdef BLUETOOTH_ENABLE
#include "connection.h"
#endif

enum { BASE, FN };
enum alpha_keycodes {
    ALPHA_BT1 = QK_KB_0, ALPHA_BT2, ALPHA_BT3,
    ALPHA_PAIR_HOLD, ALPHA_USB, ALPHA_BT, ALPHA_AUTO
};

// Exact electrical matrix order recovered from the official payloads.
// KC_NO entries are not physical keys. Both B keys and both spacebars remain.
const uint16_t PROGMEM keymaps[][MATRIX_ROWS][MATRIX_COLS] = {
    [BASE] = {
        {KC_6,    KC_T,    KC_A,    KC_S,    KC_X,    KC_Z,    KC_SPC,  KC_NO},
        {KC_4,    KC_5,    KC_TAB,  KC_CAPS, KC_V,    KC_C,    KC_LGUI, KC_LALT},
        {KC_2,    KC_3,    KC_W,    KC_Q,    KC_G,    KC_B,    MO(FN),  KC_LCTL},
        {KC_ESC,  KC_1,    KC_R,    KC_E,    KC_D,    KC_F,    KC_LSFT, KC_NO},
        {KC_8,    KC_7,    KC_K,    KC_J,    KC_NO,   KC_NO,   KC_NO,   KC_NO},
        {KC_0,    KC_9,    KC_SCLN, KC_L,    KC_NO,   KC_NO,   KC_NO,   KC_NO},
        {KC_EQL,  KC_MINS, KC_ENT,  KC_QUOT, KC_NO,   KC_NO,   KC_NO,   KC_NO},
        {KC_BSLS, KC_BSPC, KC_SLSH, KC_RSFT, KC_NO,   KC_NO,   KC_NO,   KC_NO},
        {KC_LBRC, KC_RBRC, KC_COMM, KC_DOT,  KC_NO,   KC_NO,   KC_NO,   KC_NO},
        {KC_O,    KC_P,    KC_N,    KC_M,    KC_NO,   KC_NO,   KC_NO,   KC_NO},
        {KC_U,    KC_I,    KC_SPC,  KC_B,    KC_RCTL, KC_NO,   KC_NO,   KC_NO},
        {KC_H,    KC_Y,    KC_RGUI, KC_RALT, MO(FN),  KC_NO,   KC_NO,   KC_NO},
    },
    [FN] = {
        {KC_F6,   RM_TOGG, ALPHA_AUTO, RM_SATU, RM_SATD, KC_TRNS, KC_TRNS, KC_NO},
        {KC_F4,   KC_F5,   KC_TRNS, KC_TRNS, RM_VALU, RM_VALD, KC_TRNS, KC_TRNS},
        {KC_F2,   KC_F3,   ALPHA_BT2, ALPHA_BT1, KC_TRNS, ALPHA_BT, KC_TRNS, KC_TRNS},
        {KC_GRV,  KC_F1,   RM_NEXT, ALPHA_BT3, RM_HUED, RM_HUEU, KC_TRNS, KC_NO},
        {KC_F8,   KC_F7,   KC_DOWN, KC_LEFT, KC_NO,   KC_NO,   KC_NO,   KC_NO},
        {KC_F10,  KC_F9,   KC_TRNS, KC_RGHT, KC_NO,   KC_NO,   KC_NO,   KC_NO},
        {KC_F12,  KC_F11,  KC_TRNS, KC_TRNS, KC_NO,   KC_NO,   KC_NO,   KC_NO},
        {KC_TRNS, KC_DEL,  KC_TRNS, KC_TRNS, KC_NO,   KC_NO,   KC_NO,   KC_NO},
        {KC_HOME, KC_END,  KC_PGDN, KC_PGUP, KC_NO,   KC_NO,   KC_NO,   KC_NO},
        {KC_TRNS, ALPHA_PAIR_HOLD, KC_VOLD, KC_VOLU, KC_NO, KC_NO, KC_NO, KC_NO},
        {ALPHA_USB, KC_UP, KC_TRNS, ALPHA_BT, KC_TRNS, KC_NO, KC_NO, KC_NO},
        {KC_MUTE, KC_TRNS, KC_TRNS, KC_TRNS, KC_TRNS, KC_NO, KC_NO, KC_NO},
    },
#ifdef VIA_ENABLE
#define TRANS_ROW {KC_TRNS,KC_TRNS,KC_TRNS,KC_TRNS,KC_TRNS,KC_TRNS,KC_TRNS,KC_TRNS}
    [2] = {TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW,
           TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW},
    [3] = {TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW,
           TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW,TRANS_ROW},
#undef TRANS_ROW
#endif
};

static bool pairing_held;
static uint32_t pairing_started;

bool process_record_user(uint16_t keycode, keyrecord_t *record) {
    if (keycode == ALPHA_PAIR_HOLD) {
        pairing_held = record->event.pressed;
        if (pairing_held) pairing_started = timer_read32();
        return false;
    }
    if (keycode < ALPHA_BT1 || keycode > ALPHA_AUTO) return true;
#ifdef BLUETOOTH_ENABLE
    if (record->event.pressed) {
        if (keycode >= ALPHA_BT1 && keycode <= ALPHA_BT3) {
            if (alpha_bluetooth_request(0xC0 + keycode - ALPHA_BT1)) {
                connection_set_host_noeeprom(CONNECTION_HOST_BLUETOOTH);
            }
        } else if (keycode == ALPHA_USB) {
            connection_set_host_noeeprom(CONNECTION_HOST_USB);
        } else if (keycode == ALPHA_BT) {
            connection_set_host_noeeprom(CONNECTION_HOST_BLUETOOTH);
        } else if (keycode == ALPHA_AUTO) {
            connection_set_host_noeeprom(CONNECTION_HOST_AUTO);
        }
    }
#endif
    return false;
}

void matrix_scan_user(void) {
    // Pairing explicitly replaces the current slot's saved bond. Require a
    // deliberate two-second Fn+P hold; never trigger it at startup.
    if (pairing_held && timer_elapsed32(pairing_started) >= 2000) {
        if (alpha_bluetooth_request(0x60)) pairing_held = false;
    }
}
