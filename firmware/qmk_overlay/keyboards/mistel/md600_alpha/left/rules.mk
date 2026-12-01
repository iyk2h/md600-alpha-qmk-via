OPT_DEFS += -DALPHA_BUILD_LEFT
BLUETOOTH_ENABLE = yes
BLUETOOTH_DRIVER = custom
VIA_ENABLE = yes
EXTRALDFLAGS += -Wl,--defsym=__alpha_application_limit__=0xDC00
SRC += alpha_bt.c alpha_bluetooth.c alpha_power.c
SRC += alpha_battery.c alpha_battery_estimate.c alpha_idle.c alpha_idle_policy.c
SRC += alpha_eeprom.c alpha_eeprom_journal.c
