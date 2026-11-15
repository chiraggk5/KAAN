/* The KAAN health packet: 45 bytes, little-endian, CRC-16/CCITT-FALSE.
 * Layout and scales are documented in kaan/packet.py; both sides must match. */
#ifndef KAAN_PACKET_H
#define KAAN_PACKET_H

#include <stdint.h>
#include "kaan_dsp.h"

#ifdef __cplusplus
extern "C" {
#endif

#define KAAN_PACKET_SIZE      45
#define KAAN_PACKET_VERSION   1
#define KAAN_FLAG_RUNNING     0x0001
#define KAAN_FLAG_LOW_BATTERY 0x0002
#define KAAN_FLAG_SENSOR_FAULT 0x0004
#define KAAN_T_UNKNOWN        0xFFFFFFFFu   /* node has no clock: the gateway stamps the time on receipt */

uint16_t kaan_crc16(const uint8_t *data, uint32_t len);

/* Writes KAAN_PACKET_SIZE bytes to out. Pass f = NULL for a heartbeat (all features zero). */
void kaan_packet_encode(uint8_t *out, uint16_t node_id, uint32_t t_min, uint16_t seq, uint16_t battery_mv,
                        float temp_c, const kaan_features_t *f, uint16_t flags);

#ifdef __cplusplus
}
#endif
#endif
