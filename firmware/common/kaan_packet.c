/* KAAN health packet encoder - see kaan_packet.h and kaan/packet.py. */
#include "kaan_packet.h"

#include <math.h>
#include <string.h>

uint16_t kaan_crc16(const uint8_t *data, uint32_t len)
{
    uint16_t crc = 0xFFFF;
    for (uint32_t i = 0; i < len; i++) {
        crc ^= (uint16_t)data[i] << 8;
        for (int b = 0; b < 8; b++) crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
    }
    return crc;
}

static uint8_t *put16(uint8_t *p, uint16_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); return p + 2; }

static uint16_t scaled(float v, float scale)
{
    float x = v * scale;
    if (!(x > 0.0f)) return 0;                 /* also catches NaN */
    if (x > 65535.0f) return 65535;
    return (uint16_t)lroundf(x);
}

void kaan_packet_encode(uint8_t *out, uint16_t node_id, uint32_t t_min, uint16_t seq, uint16_t battery_mv,
                        float temp_c, const kaan_features_t *f, uint16_t flags)
{
    kaan_features_t z;
    if (!f) { memset(&z, 0, sizeof(z)); f = &z; }
    uint8_t *p = out;
    *p++ = KAAN_PACKET_VERSION;
    p = put16(p, node_id);
    p = put16(p, (uint16_t)(t_min & 0xFFFF));
    p = put16(p, (uint16_t)(t_min >> 16));
    p = put16(p, seq);
    p = put16(p, battery_mv);
    float t = temp_c * 100.0f;
    if (t > 32767.0f) t = 32767.0f;
    if (t < -32768.0f) t = -32768.0f;
    p = put16(p, (uint16_t)(int16_t)lroundf(t));
    p = put16(p, scaled(f->vel_rms, 1000.0f));
    p = put16(p, scaled(f->vel_1x, 1000.0f));
    p = put16(p, scaled(f->vel_2x, 1000.0f));
    p = put16(p, scaled(f->acc_rms, 10000.0f));
    p = put16(p, scaled(f->acc_peak, 1000.0f));
    p = put16(p, scaled(f->crest, 100.0f));
    p = put16(p, scaled(f->kurtosis, 100.0f));
    p = put16(p, scaled(f->shaft_hz, 100.0f));
    p = put16(p, scaled(f->hf_rms, 100000.0f));
    p = put16(p, scaled(f->env_floor, 1000000.0f));
    p = put16(p, scaled(f->bpfo, 100.0f));
    p = put16(p, scaled(f->bpfi, 100.0f));
    p = put16(p, scaled(f->bsf, 100.0f));
    p = put16(p, scaled(f->ftf, 100.0f));
    p = put16(p, flags);
    put16(p, kaan_crc16(out, KAAN_PACKET_SIZE - 2));
}
