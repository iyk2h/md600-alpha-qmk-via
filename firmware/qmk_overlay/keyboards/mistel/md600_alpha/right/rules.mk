OPT_DEFS += -DALPHA_BUILD_RIGHT
BLUETOOTH_ENABLE = no
EXTRALDFLAGS += -Wl,--defsym=__alpha_application_limit__=0x10000
# The right half must transmit its matrix even when USB is absent.
NO_USB_STARTUP_CHECK = yes
