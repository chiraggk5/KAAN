/* Host-side check of the firmware DSP and packet code.
 *
 *   kaan_host <capture.f32> <shaft_hz> <bpfo> <bpfi> <bsf> <ftf>
 *
 * Reads KAAN_CAPTURE_N little-endian float32 samples (g), runs the same code the
 * health node runs, and prints the features as JSON followed by the packet in hex.
 * firmware/host_test/run_host_test.py builds this and compares it with kaan/dsp.py.
 */
#include <stdio.h>
#include <stdlib.h>

#include "kaan_dsp.h"
#include "kaan_packet.h"

static kaan_dsp_t dsp;       /* about 98 kB: static, as it would be on the MCU */

int main(int argc, char **argv)
{
    if (argc != 7) { fprintf(stderr, "usage: %s capture.f32 shaft_hz bpfo bpfi bsf ftf\n", argv[0]); return 2; }
    FILE *fh = fopen(argv[1], "rb");
    if (!fh) { perror(argv[1]); return 2; }
    kaan_cfg_t cfg = { (float)atof(argv[2]), (float)atof(argv[3]), (float)atof(argv[4]), (float)atof(argv[5]), (float)atof(argv[6]) };
    kaan_dsp_init(&dsp, &cfg);
    float block[512];                     /* the IIS3DWB FIFO hands over blocks about this size */
    size_t got;
    while ((got = fread(block, sizeof(float), 512, fh)) > 0) kaan_dsp_push(&dsp, block, got);
    fclose(fh);
    kaan_features_t f;
    if (kaan_dsp_finish(&dsp, &f) != 0) { fprintf(stderr, "capture too short\n"); return 1; }
    printf("{\"acc_rms\":%.7g,\"acc_peak\":%.7g,\"crest\":%.7g,\"kurtosis\":%.7g,\"vel_rms\":%.7g,\"vel_1x\":%.7g,"
           "\"vel_2x\":%.7g,\"shaft_hz\":%.7g,\"hf_rms\":%.7g,\"env_floor\":%.7g,\"bpfo\":%.7g,\"bpfi\":%.7g,"
           "\"bsf\":%.7g,\"ftf\":%.7g,\"state_bytes\":%u}\n",
           f.acc_rms, f.acc_peak, f.crest, f.kurtosis, f.vel_rms, f.vel_1x, f.vel_2x, f.shaft_hz, f.hf_rms,
           f.env_floor, f.bpfo, f.bpfi, f.bsf, f.ftf, (unsigned)sizeof(dsp));
    uint8_t pkt[KAAN_PACKET_SIZE];
    kaan_packet_encode(pkt, 101, 123456u, 7, 3587, 41.25f, &f, KAAN_FLAG_RUNNING);
    for (int i = 0; i < KAAN_PACKET_SIZE; i++) printf("%02x", pkt[i]);
    printf("\n");
    return 0;
}
