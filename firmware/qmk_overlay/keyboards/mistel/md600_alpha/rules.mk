# Experimental port. Density is not established from a legible chip marking.
# The HT32F52352-compatible register map / 16 KiB SRAM come from stock code.
# Left code ends before its reserved settings journal at0xDC00.
MCU = cortex-m0plus
ARMV = 6
USE_FPU = no
MCU_FAMILY = HT32
MCU_SERIES = HT32F523xx
MCU_LDSCRIPT = HT32_MD600_ALPHA
MCU_STARTUP = ht32f523xx
BOARD = MD600_ALPHA
BOOTLOADER = custom
CUSTOM_MATRIX = lite
DEBOUNCE_TYPE = sym_defer_g
EXTRALDFLAGS = -Wl,--defsym=__vectors_align__=512
OPT_DEFS += -DCRT0_VTOR_INIT=TRUE
SRC += alpha_matrix.c alpha_frame.c alpha_uart.c alpha_link.c matrix.c
SRC += alpha_rgb.c alpha_maintenance.c
RGB_MATRIX_ENABLE = yes
RGB_MATRIX_DRIVER = custom
RAW_ENABLE = yes
