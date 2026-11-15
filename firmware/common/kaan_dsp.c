/* KAAN health-node feature extraction - see kaan_dsp.h. */
#include "kaan_dsp.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

#define KAAN_PI 3.14159265358979323846f
#define KAAN_G  9.80665f
#define SPEED_TOL  0.03f
#define DEFECT_TOL 0.02f
#define N_HARM 3

/* ------------------------------------------------------------------ filters */
static void biquad_lp(kaan_biquad_t *q, float fc, float fs, float Q)
{
    float w = 2.0f * KAAN_PI * fc / fs, c = cosf(w), al = sinf(w) / (2.0f * Q), a0 = 1.0f + al;
    q->b0 = (1.0f - c) * 0.5f / a0; q->b1 = (1.0f - c) / a0; q->b2 = q->b0;
    q->a1 = -2.0f * c / a0; q->a2 = (1.0f - al) / a0; q->z1 = q->z2 = 0.0f;
}

static void biquad_hp(kaan_biquad_t *q, float fc, float fs, float Q)
{
    float w = 2.0f * KAAN_PI * fc / fs, c = cosf(w), al = sinf(w) / (2.0f * Q), a0 = 1.0f + al;
    q->b0 = (1.0f + c) * 0.5f / a0; q->b1 = -(1.0f + c) / a0; q->b2 = q->b0;
    q->a1 = -2.0f * c / a0; q->a2 = (1.0f - al) / a0; q->z1 = q->z2 = 0.0f;
}

static inline float biquad(kaan_biquad_t *q, float x)
{
    float y = q->b0 * x + q->z1;
    q->z1 = q->b1 * x - q->a1 * y + q->z2;
    q->z2 = q->b2 * x - q->a2 * y;
    return y;
}

/* Start a filter as if it had seen the constant x0 forever (gravity is a 1 g step otherwise). */
static void biquad_prime(kaan_biquad_t *q, float x0, float dc_gain)
{
    float y = dc_gain * x0;
    q->z1 = y - q->b0 * x0;
    q->z2 = q->b2 * x0 - q->a2 * y;
}

/* Butterworth section Qs */
static const float Q4[2] = { 0.54119610f, 1.30656296f };
static const float Q6[3] = { 0.51763809f, 0.70710678f, 1.93185165f };

void kaan_dsp_init(kaan_dsp_t *d, const kaan_cfg_t *cfg)
{
    memset(d, 0, sizeof(*d));
    d->cfg = *cfg;
    for (int i = 0; i < 3; i++) biquad_lp(&d->lp_lo[i], 1200.0f, KAAN_FS, Q6[i]);
    for (int i = 0; i < 2; i++) biquad_hp(&d->bp_hp[i], KAAN_ENV_LO_HZ, KAAN_FS, Q4[i]);
    for (int i = 0; i < 2; i++) biquad_lp(&d->bp_lp[i], KAAN_ENV_HI_HZ, KAAN_FS, Q4[i]);
    for (int i = 0; i < 3; i++) biquad_lp(&d->lp_env[i], KAAN_ENV_LP_HZ, KAAN_FS, Q6[i]);
    d->vmax = -1e30f;
    d->vmin = 1e30f;
}

void kaan_dsp_push(kaan_dsp_t *d, const float *x, size_t n)
{
    for (size_t i = 0; i < n && d->n < KAAN_CAPTURE_N; i++) {
        float v = x[i];
        if (d->n == 0) {
            for (int k = 0; k < 3; k++) biquad_prime(&d->lp_lo[k], v, 1.0f);
            biquad_prime(&d->bp_hp[0], v, 0.0f);
        }
        double dv = v;
        d->s1 += dv; d->s2 += dv * dv; d->s3 += dv * dv * dv; d->s4 += dv * dv * dv * dv;
        if (v > d->vmax) d->vmax = v;
        if (v < d->vmin) d->vmin = v;

        float lo = biquad(&d->lp_lo[2], biquad(&d->lp_lo[1], biquad(&d->lp_lo[0], v)));
        if (d->n % KAAN_DEC_LO == 0 && d->n_lo < KAAN_LEN_LO) d->lo_re[d->n_lo++] = lo;

        float b = biquad(&d->bp_lp[1], biquad(&d->bp_lp[0], biquad(&d->bp_hp[1], biquad(&d->bp_hp[0], v))));
        d->hf2 += (double)b * b;
        float e = biquad(&d->lp_env[2], biquad(&d->lp_env[1], biquad(&d->lp_env[0], fabsf(b))));
        if (d->n % KAAN_DEC_ENV == 0 && d->n_env < KAAN_LEN_ENV) d->env_re[d->n_env++] = e;
        d->n++;
    }
}

/* ---------------------------------------------------------------------- FFT */
void kaan_fft(float *re, float *im, uint32_t n)
{
    for (uint32_t i = 1, j = 0; i < n; i++) {           /* bit reversal */
        uint32_t bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) {
            float t = re[i]; re[i] = re[j]; re[j] = t;
            t = im[i]; im[i] = im[j]; im[j] = t;
        }
    }
    for (uint32_t len = 2; len <= n; len <<= 1) {
        float ang = -2.0f * KAAN_PI / (float)len;
        float wr = cosf(ang), wi = sinf(ang);
        for (uint32_t i = 0; i < n; i += len) {
            float cr = 1.0f, ci = 0.0f;
            for (uint32_t k = 0; k < len / 2; k++) {
                uint32_t a = i + k, b = a + len / 2;
                float tr = re[b] * cr - im[b] * ci, ti = re[b] * ci + im[b] * cr;
                re[b] = re[a] - tr; im[b] = im[a] - ti;
                re[a] += tr; im[a] += ti;
                float nr = cr * wr - ci * wi;
                ci = cr * wi + ci * wr; cr = nr;
            }
        }
    }
}

/* Remove the mean, apply a Hann window over len samples, zero-pad to n, transform,
 * and leave the magnitude in re[0..n/2]. Returns sum(w) in *s1 and sum(w^2) in *s2. */
static void windowed_magnitude(float *re, float *im, uint32_t len, uint32_t n, float *s1, float *s2)
{
    double mean = 0.0, a = 0.0, b = 0.0;
    for (uint32_t i = 0; i < len; i++) mean += re[i];
    mean /= (double)len;
    for (uint32_t i = 0; i < len; i++) {
        float w = 0.5f * (1.0f - cosf(2.0f * KAAN_PI * (float)i / (float)(len - 1)));
        re[i] = (re[i] - (float)mean) * w;
        a += w; b += (double)w * w;
    }
    for (uint32_t i = len; i < n; i++) re[i] = 0.0f;
    memset(im, 0, n * sizeof(float));
    kaan_fft(re, im, n);
    for (uint32_t k = 0; k <= n / 2; k++) re[k] = sqrtf(re[k] * re[k] + im[k] * im[k]);
    *s1 = (float)a; *s2 = (float)b;
}

static int cmp_float(const void *a, const void *b)
{
    float x = *(const float *)a, y = *(const float *)b;
    return (x > y) - (x < y);
}

static float line_amp(const float *amp, uint32_t k, uint32_t kmax, float pad)
{
    uint32_t lo = k > 3 ? k - 3 : 1, hi = k + 3 < kmax ? k + 3 : kmax;
    float s = 0.0f;
    for (uint32_t i = lo; i <= hi; i++) s += amp[i] * amp[i];
    return sqrtf(s / (1.5f * pad));        /* Hann noise bandwidth is 1.5 bins; zero padding oversamples the lobe */
}

int kaan_dsp_finish(kaan_dsp_t *d, kaan_features_t *o)
{
    if (d->n < KAAN_CAPTURE_N) return -1;
    memset(o, 0, sizeof(*o));

    /* --- time-domain statistics from running sums (central moments) --- */
    double n = (double)d->n, m = d->s1 / n, m2 = d->s2 / n, m3 = d->s3 / n, m4 = d->s4 / n;
    double var = m2 - m * m;
    double c4 = m4 - 4.0 * m * m3 + 6.0 * m * m * m2 - 3.0 * m * m * m * m;
    o->acc_rms = (float)sqrt(var > 0 ? var : 0);
    float up = d->vmax - (float)m, dn = (float)m - d->vmin;
    o->acc_peak = up > dn ? up : dn;
    o->crest = o->acc_rms > 0 ? o->acc_peak / o->acc_rms : 0.0f;
    o->kurtosis = var > 0 ? (float)(c4 / (var * var)) : 0.0f;
    o->hf_rms = (float)sqrt(d->hf2 / n);

    /* --- low path: velocity --- */
    const float fs_lo = KAAN_FS / (float)KAAN_DEC_LO, df = fs_lo / (float)KAAN_N_LO;
    const float pad = (float)KAAN_N_LO / (float)KAAN_LEN_LO;
    float s1, s2;
    float *mag = d->lo_re;
    windowed_magnitude(d->lo_re, d->lo_im, KAAN_LEN_LO, KAAN_N_LO, &s1, &s2);
    double acc = 0.0;
    uint32_t ka = (uint32_t)ceilf(10.0f / df), kb = (uint32_t)floorf(1000.0f / df);
    for (uint32_t k = ka; k <= kb; k++) {
        float conv = KAAN_G * 1000.0f / (2.0f * KAAN_PI * (float)k * df);
        acc += (double)mag[k] * mag[k] * conv * conv;
    }
    o->vel_rms = (float)sqrt(2.0 * acc / ((double)KAAN_N_LO * s2));     /* Parseval, window power s2 */
    /* amplitude spectrum, g peak */
    for (uint32_t k = 0; k <= KAAN_N_LO / 2; k++) mag[k] *= 2.0f / s1;
    uint32_t k_lo = (uint32_t)floorf(d->cfg.shaft_hz * (1.0f - SPEED_TOL) / df);
    uint32_t k_hi = (uint32_t)ceilf(d->cfg.shaft_hz * (1.0f + SPEED_TOL) / df);
    if (k_lo < 1) k_lo = 1;
    uint32_t k1 = k_lo;
    for (uint32_t k = k_lo; k <= k_hi; k++) if (mag[k] > mag[k1]) k1 = k;
    /* a real 1x line stands well clear of its neighbours just outside the search band */
    float nb = 0.5f * (mag[k_lo > 8 ? k_lo - 8 : 1] + mag[k_hi + 8]);
    float shaft = d->cfg.shaft_hz;
    if (mag[k1] > 3.0f * nb && k1 > 1) {
        float a = logf(mag[k1 - 1] + 1e-30f), b = logf(mag[k1] + 1e-30f), c = logf(mag[k1 + 1] + 1e-30f);
        float den = a - 2.0f * b + c, delta = fabsf(den) > 1e-12f ? 0.5f * (a - c) / den : 0.0f;
        if (delta > 0.5f) delta = 0.5f;
        if (delta < -0.5f) delta = -0.5f;
        shaft = ((float)k1 + delta) * df;
    }
    o->shaft_hz = shaft;
    float a1 = line_amp(mag, k1, KAAN_N_LO / 2, pad);
    uint32_t k2c = (uint32_t)(2.0f * shaft / df + 0.5f), k2 = k2c;
    for (uint32_t k = k2c - 3; k <= k2c + 3; k++) if (mag[k] > mag[k2]) k2 = k;
    float a2 = line_amp(mag, k2, KAAN_N_LO / 2, pad);
    o->vel_1x = a1 * KAAN_G * 1000.0f / (2.0f * KAAN_PI * shaft) / 1.41421356f;
    o->vel_2x = a2 * KAAN_G * 1000.0f / (2.0f * KAAN_PI * 2.0f * shaft) / 1.41421356f;

    /* --- envelope path: bearing defect frequencies --- */
    const float fs_env = KAAN_FS / (float)KAAN_DEC_ENV, dfe = fs_env / (float)KAAN_N_ENV;
    float *env = d->env_re;
    windowed_magnitude(d->env_re, d->env_im, KAAN_LEN_ENV, KAAN_N_ENV, &s1, &s2);
    /* |x| of a band-limited signal averages 2/pi of its envelope: scale to match a Hilbert envelope */
    for (uint32_t k = 0; k <= KAAN_N_ENV / 2; k++) env[k] *= (2.0f / s1) * (KAAN_PI / 2.0f);
    const float orders[4] = { d->cfg.order_bpfo, d->cfg.order_bpfi, d->cfg.order_bsf, d->cfg.order_ftf };
    float omax = 0.0f;
    for (int i = 0; i < 4; i++) if (orders[i] > omax) omax = orders[i];
    const float max_mod = KAAN_ENV_LP_HZ;
    float f_hi = 3.6f * omax * shaft;
    if (f_hi > max_mod) f_hi = max_mod;
    uint32_t fa = (uint32_t)ceilf(5.0f / dfe), fb = (uint32_t)floorf(f_hi / dfe), nf = 0;
    float *scratch = d->lo_im;              /* the low path is finished: reuse its buffer */
    for (uint32_t k = fa; k <= fb && nf < KAAN_N_LO; k++) scratch[nf++] = env[k];
    qsort(scratch, nf, sizeof(float), cmp_float);
    float floor_ = nf ? (nf & 1 ? scratch[nf / 2] : 0.5f * (scratch[nf / 2 - 1] + scratch[nf / 2])) : 0.0f;
    if (floor_ < 1e-12f) floor_ = 1e-12f;
    o->env_floor = floor_;
    float *res[4] = { &o->bpfo, &o->bpfi, &o->bsf, &o->ftf };
    for (int i = 0; i < 4; i++) {
        float f0 = orders[i] * shaft, sum = 0.0f;
        int cnt = 0;
        for (int h = 1; h <= N_HARM; h++) {
            float fh = (float)h * f0;
            if (fh > 0.98f * max_mod) break;
            float half = DEFECT_TOL * fh;
            if (half < 0.75f) half = 0.75f;
            uint32_t a = (uint32_t)floorf((fh - half) / dfe), b = (uint32_t)ceilf((fh + half) / dfe);
            if (a < 1) a = 1;
            if (b > KAAN_N_ENV / 2) b = KAAN_N_ENV / 2;
            float pk = 0.0f;
            for (uint32_t k = a; k <= b; k++) if (env[k] > pk) pk = env[k];
            sum += pk / floor_;
            cnt++;
        }
        *res[i] = cnt ? sum / (float)cnt : 0.0f;
    }
    return 0;
}
