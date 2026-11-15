/* KAAN health-node feature extraction - portable C99, single-precision float.
 *
 * Streams one 2-second capture from an IIS3DWB (26,667 Hz) through two
 * decimating paths, so the whole capture never has to sit in RAM:
 *
 *   low path   low-pass 1.2 kHz, keep every 8th sample  -> 6,720 samples at 3.33 kHz
 *              -> velocity RMS 10-1000 Hz (ISO 20816), 1x and 2x running speed
 *   env path   band-pass 1.6-6.3 kHz, rectify, low-pass 600 Hz, keep every 16th sample
 *              -> 3,360 samples at 1.67 kHz -> envelope spectrum -> bearing defect ratios
 *
 * RAM: sizeof(kaan_dsp_t) is about 98 kB. Fits an ESP32-S3 or nRF52840; for a
 * smaller MCU halve KAAN_N_LO / KAAN_N_ENV and the capture length together.
 *
 * The reference implementation is kaan/dsp.py (full-length FFTs, numpy).
 * firmware/host_test checks this port against it on the same signals.
 */
#ifndef KAAN_DSP_H
#define KAAN_DSP_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define KAAN_FS          26667.0f
#define KAAN_CAPTURE_N   53760u     /* 2.016 s */
#define KAAN_DEC_LO      8u
#define KAAN_LEN_LO      (KAAN_CAPTURE_N / KAAN_DEC_LO)    /* 6720 */
#define KAAN_N_LO        8192u
#define KAAN_DEC_ENV     16u
#define KAAN_LEN_ENV     (KAAN_CAPTURE_N / KAAN_DEC_ENV)   /* 3360 */
#define KAAN_N_ENV       4096u
#define KAAN_ENV_LO_HZ   1575.0f
#define KAAN_ENV_HI_HZ   6300.0f
#define KAAN_ENV_LP_HZ   600.0f     /* highest modulation frequency kept */

typedef struct {
    float shaft_hz;        /* rated speed, rpm / 60 */
    float order_bpfo;      /* bearing defect orders (multiples of shaft speed) */
    float order_bpfi;
    float order_bsf;
    float order_ftf;
} kaan_cfg_t;

typedef struct {
    float acc_rms;         /* g */
    float acc_peak;        /* g */
    float crest;
    float kurtosis;
    float vel_rms;         /* mm/s RMS, 10-1000 Hz */
    float vel_1x;          /* mm/s RMS at running speed */
    float vel_2x;          /* mm/s RMS at twice running speed */
    float shaft_hz;        /* estimated running speed */
    float hf_rms;          /* g RMS in the envelope band */
    float env_floor;       /* g, median of the envelope spectrum */
    float bpfo, bpfi, bsf, ftf;   /* envelope peak / floor, mean over harmonics */
} kaan_features_t;

typedef struct { float b0, b1, b2, a1, a2, z1, z2; } kaan_biquad_t;

typedef struct {
    kaan_cfg_t cfg;
    kaan_biquad_t lp_lo[3], bp_hp[2], bp_lp[2], lp_env[3];
    uint32_t n, n_lo, n_env;
    double s1, s2, s3, s4, hf2;
    float vmax, vmin;
    float lo_re[KAAN_N_LO], lo_im[KAAN_N_LO];
    float env_re[KAAN_N_ENV], env_im[KAAN_N_ENV];
} kaan_dsp_t;

void kaan_dsp_init(kaan_dsp_t *d, const kaan_cfg_t *cfg);
/* Feed acceleration samples in g, in any block size, until KAAN_CAPTURE_N have been pushed. */
void kaan_dsp_push(kaan_dsp_t *d, const float *acc_g, size_t n);
/* Returns 0 on success, -1 if fewer than KAAN_CAPTURE_N samples were pushed. */
int kaan_dsp_finish(kaan_dsp_t *d, kaan_features_t *out);

/* Radix-2 in-place complex FFT (n must be a power of two). Exposed for the host test. */
void kaan_fft(float *re, float *im, uint32_t n);

#ifdef __cplusplus
}
#endif
#endif
