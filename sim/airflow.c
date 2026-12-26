/* Air rising past a warm finned collar on an upright shaft.
 *
 * Laminar, incompressible flow with Boussinesq buoyancy, stepped in time to a
 * steady state on a staggered cylindrical grid (r, angle, z). The metal is one
 * temperature. Fins along the shaft use half of one fin pitch, with a mirror
 * plane down the middle of the slot and another down the middle of the fin.
 * Ring fins and a bare shaft are the same everywhere round the shaft, so one
 * cell of angle is enough. Radiation is not here.
 *
 * The room is still: air drawn in through an open edge starts at rest and has to be
 * accelerated. Without that a short warm piece slowly winds up a false draught.
 *
 * It checks and calibrates the quick formulas of thermal.py. Nothing else in the
 * repository needs it. To run every case again (about ten minutes, needs cc):
 *
 *   python3 -m sim airflow
 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { FLUID, HOT, COLD }; /* COLD is a wall that takes no heat */
#define NG 2

static int nr, nt, nz, sj, sk;
#define AT(i, j, k) (((k) + NG) * sk + ((j) + NG) * sj + (i) + NG)

static double get(int argc, char **argv, const char *name, double other) {
    size_t n = strlen(name);
    for (int a = 1; a < argc; a++)
        if (!strncmp(argv[a], name, n) && argv[a][n] == '=') return atof(argv[a] + n + 1);
    return other;
}

static inline float limited(float a, float b) { return a * b > 0 ? 2 * a * b / (a + b) : 0; }

/* c df/dx from the upwind side, second order where the field is smooth (van Leer) */
static inline float carry(float c, float mm, float m, float o, float p, float pp, float d) {
    if (c > 0) return c * ((o + 0.5f * limited(o - m, p - o)) - (m + 0.5f * limited(m - mm, o - m))) / d;
    return c * ((p - 0.5f * limited(pp - p, p - o)) - (o - 0.5f * limited(p - o, o - m))) / d;
}

int main(int argc, char **argv) {
    const char *kind = "along";
    for (int a = 1; a < argc; a++)
        if (!strncmp(argv[a], "kind=", 5)) kind = argv[a] + 5;
    int along = !strcmp(kind, "along"), rings = !strcmp(kind, "rings");

    /* lengths arrive in mm */
    double fins = get(argc, argv, "n", 18), thick = 1e-3 * get(argc, argv, "t", 2);
    double root = 1e-3 * get(argc, argv, "root", 27.5), tip = 1e-3 * get(argc, argv, "tip", 38);
    double len = 1e-3 * get(argc, argv, "len", 200), gap = 1e-3 * get(argc, argv, "gap", 13);
    double cap = 1e-3 * get(argc, argv, "cap", 38), low = 1e-3 * get(argc, argv, "low", 28.6);
    double rise = get(argc, argv, "rise", 20), room = 273.15 + get(argc, argv, "room", 22);
    double dr = 1e-3 * get(argc, argv, "dr", 1), dz = 1e-3 * get(argc, argv, "dz", 2);
    double seconds = get(argc, argv, "seconds", 5), above = 1e-3 * get(argc, argv, "above", 90);
    double below = 1e-3 * get(argc, argv, "below", 40), wide = 1e-3 * get(argc, argv, "wide", 60);
    int sweeps = (int)get(argc, argv, "sweeps", 16);
    nt = along ? (int)get(argc, argv, "cells", 12) : 1;

    double film = room + rise / 2;
    double mu = 1.458e-6 * pow(film, 1.5) / (film + 110.4), rho = 101325 / (287.05 * film);
    double k_air = 2.64638e-3 * pow(film, 1.5) / (film + 245.4 * pow(10, -12 / film));
    double cp = 1007, nu = mu / rho, alpha = k_air / (rho * cp), lift = 9.81 * rise / film;

    double inner = fmin(fmin(root, low), cap);
    double r0 = inner - 2 * dr, half = along ? M_PI / fins : M_PI;
    double da = half / nt;
    if (along && tip * sin(da / 2) >= thick / 2) {
        fprintf(stderr, "a fin this thin falls between the grid's angles: use more cells\n");
        return 1;
    }
    nr = (int)lround((fmax(tip, cap) + wide - r0) / dr);
    nz = (int)lround((below + len + gap + above) / dz);
    sj = nr + 2 * NG;
    sk = sj * (nt + 2 * NG);
    size_t cells = (size_t)sk * (nz + 2 * NG);
#define FIELD(name) float *name = calloc(cells, sizeof(float))
    FIELD(u); FIELD(v); FIELD(w); FIELD(un); FIELD(vn); FIELD(wn);
    FIELD(p); FIELD(T); FIELD(Tn); FIELD(rhs); FIELD(cw); FIELD(ce); FIELD(cs); FIELD(cn); FIELD(cb); FIELD(ct); FIELD(cc);
    unsigned char *m = calloc(cells, 1), *au = calloc(cells, 1), *av = calloc(cells, 1), *aw = calloc(cells, 1);

    double pitch = rings ? (len - thick) / (fins - 1) : 1;
    for (int k = -NG; k < nz + NG; k++)
        for (int j = -NG; j < nt + NG; j++)
            for (int i = -NG; i < nr + NG; i++) {
                double r = r0 + (i + 0.5) * dr, z = (k + 0.5) * dz - below;
                int jj = j < 0 ? -1 - j : j >= nt ? 2 * nt - 1 - j : j;
                if (jj < 0) jj = 0;
                double a = (jj + 0.5) * da;
                int c = FLUID;
                if (z < 0) c = r < low ? COLD : FLUID;
                else if (z > len + gap) c = r < cap ? COLD : FLUID;
                else if (r < root) c = z < len ? HOT : COLD;
                else if (z < len && r < tip) {
                    if (along && r * sin(half - a) < thick / 2) c = HOT;
                    if (rings && fmod(z, pitch) < thick) c = HOT;
                }
                m[AT(i, j, k)] = c;
                T[AT(i, j, k)] = c == HOT;
            }
    for (int k = 0; k <= nz; k++)
        for (int j = 0; j <= nt; j++)
            for (int i = 0; i <= nr; i++) {
                int o = AT(i, j, k);
                au[o] = j < nt && k < nz && !m[o] && !m[o - 1];
                av[o] = i < nr && k < nz && j > 0 && j < nt && !m[o] && !m[o - sj];
                aw[o] = i < nr && j < nt && !m[o] && !m[o - sk];
            }
    /* the mirror planes and the open edges need the masks one layer out */
#define MIRROR(f, sign)                                                              \
    for (int k = -NG; k < nz + NG; k++)                                              \
        for (int i = -NG; i < nr + NG; i++) {                                        \
            f[AT(i, -1, k)] = sign f[AT(i, 0, k)];                                   \
            f[AT(i, -2, k)] = sign f[AT(i, nt > 1 ? 1 : 0, k)];                      \
            f[AT(i, nt, k)] = sign f[AT(i, nt - 1, k)];                              \
            f[AT(i, nt + 1, k)] = sign f[AT(i, nt > 1 ? nt - 2 : 0, k)];             \
        }
#define OPEN(f)                                                                      \
    for (int j = -NG; j < nt + NG; j++) {                                            \
        for (int k = 0; k < nz; k++)                                                 \
            f[AT(nr, j, k)] = f[AT(nr + 1, j, k)] = f[AT(nr - 1, j, k)];             \
        for (int i = -NG; i < nr + NG; i++) {                                        \
            f[AT(i, j, -1)] = f[AT(i, j, -2)] = f[AT(i, j, 0)];                      \
            f[AT(i, j, nz)] = f[AT(i, j, nz + 1)] = f[AT(i, j, nz - 1)];             \
        }                                                                            \
    }
    MIRROR(aw, ) MIRROR(au, )
    for (int j = -NG; j < nt + NG; j++) {
        for (int k = 0; k <= nz; k++) aw[AT(nr, j, k)] = aw[AT(nr + 1, j, k)] = aw[AT(nr - 1, j, k)];
        for (int i = 0; i <= nr; i++) {
            au[AT(i, j, -1)] = au[AT(i, j, -2)] = au[AT(i, j, 0)];
            au[AT(i, j, nz)] = au[AT(i, j, nz + 1)] = au[AT(i, j, nz - 1)];
        }
    }

    /* pressure equation: one weight per face, none through a wall */
    for (int k = 0; k < nz; k++)
        for (int j = 0; j < nt; j++)
            for (int i = 0; i < nr; i++) {
                int o = AT(i, j, k);
                if (m[o]) continue;
                double r = r0 + (i + 0.5) * dr, lr = (r - dr / 2) / (r * dr * dr), hr = (r + dr / 2) / (r * dr * dr);
                double la = 1 / (r * r * da * da), lz = 1 / (dz * dz);
                cw[o] = au[o] ? lr : 0;
                ce[o] = i == nr - 1 ? 2 * hr : au[AT(i + 1, j, k)] ? hr : 0;
                cs[o] = av[o] ? la : 0;
                cn[o] = j + 1 < nt && av[AT(i, j + 1, k)] ? la : 0;
                cb[o] = k == 0 ? 2 * lz : aw[o] ? lz : 0;
                ct[o] = k == nz - 1 ? 2 * lz : aw[AT(i, j, k + 1)] ? lz : 0;
                cc[o] = 1 / (cw[o] + ce[o] + cs[o] + cn[o] + cb[o] + ct[o]);
            }
    /* edge weights are doubled (half a cell to p = 0); the ghosts stay at zero */

    double ra = (root + dr) * da;
    double still = alpha * (1 / (dr * dr) + (nt > 1 ? 1 / (ra * ra) : 0) + 1 / (dz * dz));
    double dt = fmin(0.22 / still, get(argc, argv, "dt", 2.5) * 1e-3);
    int steps = (int)(seconds / dt);
    double heat = 0, before = 0;
    for (int s = 0; s <= steps; s++) {
        /* heat */
        double q = 0;
        for (int k = 0; k < nz; k++)
            for (int j = 0; j < nt; j++)
                for (int i = 0; i < nr; i++) {
                    int o = AT(i, j, k);
                    if (m[o]) { Tn[o] = T[o]; continue; }
                    float r = r0 + (i + 0.5) * dr, rl = r - dr / 2, rh = r + dr / 2, t = T[o], sum = 0;
                    int step[6] = {-1, 1, -sj, sj, -sk, sk};
                    float speed[6] = {u[o], u[o + 1], v[o], v[o + sj], w[o], w[o + sk]};
                    float face[6] = {rl / (r * dr), rh / (r * dr), 1 / (r * da), 1 / (r * da), 1 / dz, 1 / dz};
                    float dist[6] = {dr, dr, r * da, r * da, dz, dz};
                    for (int f = 0; f < 6; f++) {
                        int b = o + step[f];
                        if (m[b] == HOT) {
                            float in = alpha * 2 * (1 - t) / dist[f] * face[f];
                            sum += in;
                            q += in * r;
                        } else if (m[b] == FLUID) {
                            sum += alpha * (T[b] - t) / dist[f] * face[f];
                            float out = f & 1 ? speed[f] : -speed[f];
                            if (out == 0) continue;
                            int up = out > 0 ? o : b, on = out > 0 ? b : o, back = 2 * up - on;
                            float tf = T[up];
                            if (!m[back]) tf += 0.5f * limited(T[up] - T[back], T[on] - T[up]);
                            sum -= out * tf * face[f];
                        }
                    }
                    Tn[o] = t + dt * sum;
                }
        heat = q * dr * da * dz * rho * cp * rise * (along ? 2 * fins : 2);
        { float *x = T; T = Tn; Tn = x; }
        MIRROR(T, )
        for (int j = -NG; j < nt + NG; j++) {
            for (int k = 0; k < nz; k++)
                T[AT(nr, j, k)] = T[AT(nr + 1, j, k)] = u[AT(nr, j < 0 ? 0 : j >= nt ? nt - 1 : j, k)] > 0 ? T[AT(nr - 1, j, k)] : 0;
            for (int i = 0; i < nr; i++) {
                int jj = j < 0 ? 0 : j >= nt ? nt - 1 : j;
                T[AT(i, j, -1)] = T[AT(i, j, -2)] = w[AT(i, jj, 0)] < 0 ? T[AT(i, j, 0)] : 0;
                T[AT(i, j, nz)] = T[AT(i, j, nz + 1)] = w[AT(i, jj, nz)] > 0 ? T[AT(i, j, nz - 1)] : 0;
            }
        }

        /* momentum: a wall beside a sliding flow is half a cell away, so the ghost is the mirror image */
#define BESIDE(f, on, b) ((on)[b] ? (f)[b] : -f0)
        for (int k = 0; k <= nz; k++)
            for (int j = 0; j < nt; j++)
                for (int i = 0; i <= nr; i++) {
                    int o = AT(i, j, k);
                    float r = r0 + (i + 0.5) * dr;
                    if (k < nz && au[o]) {
                        float f0 = u[o], rf = r0 + i * dr, da1 = rf * da;
                        float vv = 0.25f * (v[o] + v[o - 1] + v[o + sj] + v[o + sj - 1]);
                        float ww = 0.25f * (w[o] + w[o - 1] + w[o + sk] + w[o + sk - 1]);
                        float s1 = BESIDE(u, au, o - sj), n1 = BESIDE(u, au, o + sj), b1 = BESIDE(u, au, o - sk), t1 = BESIDE(u, au, o + sk);
                        float e1 = i < nr ? u[o + 1] : fmaxf(f0, 0);
                        float side = nt > 1 ? carry(vv, s1, s1, f0, n1, n1, da1) : 0;
                        float move = carry(f0, i > 1 ? u[o - 2] : 0, u[o - 1], f0, e1, i < nr - 1 ? u[o + 2] : e1, dr) + side
                                   + carry(ww, au[o - sk] && au[o - 2 * sk] ? u[o - 2 * sk] : b1, b1, f0, t1, au[o + sk] && au[o + 2 * sk] ? u[o + 2 * sk] : t1, dz);
                        float rub = ((rf + dr / 2) * (e1 - f0) - (rf - dr / 2) * (f0 - u[o - 1])) / (rf * dr * dr) - f0 / (rf * rf)
                                  + (nt > 1 ? (s1 + n1 - 2 * f0) / (da1 * da1) : 0) + (b1 + t1 - 2 * f0) / (dz * dz);
                        un[o] = f0 + dt * (nu * rub - move);
                    }
                    if (i < nr && k < nz && av[o]) {
                        float f0 = v[o], da1 = r * da;
                        float uu = 0.25f * (u[o] + u[o + 1] + u[o - sj] + u[o - sj + 1]);
                        float ww = 0.25f * (w[o] + w[o + sk] + w[o - sj] + w[o - sj + sk]);
                        float w1 = BESIDE(v, av, o - 1), e1 = i < nr - 1 ? BESIDE(v, av, o + 1) : f0;
                        float b1 = k ? BESIDE(v, av, o - sk) : f0, t1 = k < nz - 1 ? BESIDE(v, av, o + sk) : f0;
                        float move = carry(uu, w1, w1, f0, e1, e1, dr) + carry(f0, v[o - sj], v[o - sj], f0, v[o + sj], v[o + sj], da1)
                                   + carry(ww, b1, b1, f0, t1, t1, dz) + uu * f0 / r;
                        float rub = ((r + dr / 2) * (e1 - f0) - (r - dr / 2) * (f0 - w1)) / (r * dr * dr) - f0 / (r * r)
                                  + (v[o - sj] + v[o + sj] - 2 * f0) / (da1 * da1) + (b1 + t1 - 2 * f0) / (dz * dz);
                        vn[o] = f0 + dt * (nu * rub - move);
                    }
                    if (i < nr && aw[o]) {
                        float f0 = w[o], da1 = r * da;
                        float uu = 0.25f * (u[o] + u[o + 1] + u[o - sk] + u[o - sk + 1]);
                        float vv = 0.25f * (v[o] + v[o + sj] + v[o - sk] + v[o - sk + sj]);
                        if (k == 0 || k == nz) { uu = k ? 0.5f * (u[o - sk] + u[o - sk + 1]) : 0.5f * (u[o] + u[o + 1]); vv = 0; }
                        float w1 = BESIDE(w, aw, o - 1), e1 = i < nr - 1 ? BESIDE(w, aw, o + 1) : f0;
                        float s1 = BESIDE(w, aw, o - sj), n1 = BESIDE(w, aw, o + sj);
                        float b1 = k ? w[o - sk] : fminf(f0, 0), t1 = k < nz ? w[o + sk] : fmaxf(f0, 0);
                        float ww1 = aw[o - 1] && aw[o - 2] ? w[o - 2] : w1, ee1 = i < nr - 2 && aw[o + 1] && aw[o + 2] ? w[o + 2] : e1;
                        float side = nt > 1 ? carry(vv, aw[o - sj] && aw[o - 2 * sj] ? w[o - 2 * sj] : s1, s1, f0, n1, aw[o + sj] && aw[o + 2 * sj] ? w[o + 2 * sj] : n1, da1) : 0;
                        float move = carry(uu, ww1, w1, f0, e1, ee1, dr) + side
                                   + carry(f0, k > 1 ? w[o - 2 * sk] : b1, b1, f0, t1, k < nz - 1 ? w[o + 2 * sk] : t1, dz);
                        float rub = ((r + dr / 2) * (e1 - f0) - (r - dr / 2) * (f0 - w1)) / (r * dr * dr)
                                  + (nt > 1 ? (s1 + n1 - 2 * f0) / (da1 * da1) : 0) + (b1 + t1 - 2 * f0) / (dz * dz);
                        wn[o] = f0 + dt * (nu * rub - move + lift * 0.5f * (T[o] + T[o - sk]));
                    }
                }

        /* pressure that makes the flow keep its volume */
        for (int k = 0; k < nz; k++)
            for (int j = 0; j < nt; j++)
                for (int i = 0; i < nr; i++) {
                    int o = AT(i, j, k);
                    if (m[o]) continue;
                    float r = r0 + (i + 0.5) * dr;
                    rhs[o] = (((r + dr / 2) * un[o + 1] - (r - dr / 2) * un[o]) / (r * dr) + (vn[o + sj] - vn[o]) / (r * da)
                              + (wn[o + sk] - wn[o]) / dz) / dt;
                }
        float over = 1.75f;
        int turns = s < 40 ? 4 * sweeps : sweeps;
        for (int n = 0; n < 2 * turns; n++)
            for (int k = 0; k < nz; k++)
                for (int j = 0; j < nt; j++)
                    for (int i = (j + k + n) & 1; i < nr; i += 2) {
                        int o = AT(i, j, k);
                        if (m[o]) continue;
                        float want = cw[o] * p[o - 1] + ce[o] * p[o + 1] + cs[o] * p[o - sj] + cn[o] * p[o + sj]
                                   + cb[o] * p[o - sk] + ct[o] * p[o + sk] - rhs[o];
                        p[o] += over * (want * cc[o] - p[o]);
                    }
        for (int k = 0; k <= nz; k++)
            for (int j = 0; j < nt; j++)
                for (int i = 0; i <= nr; i++) {
                    int o = AT(i, j, k);
                    float r = r0 + (i + 0.5) * dr;
                    if (au[o]) u[o] = un[o] - dt * (p[o] - p[o - 1]) / dr * (i == nr ? 2 : 1);
                    if (av[o]) v[o] = vn[o] - dt * (p[o] - p[o - sj]) / (r * da);
                    if (aw[o]) w[o] = wn[o] - dt * (p[o] - p[o - sk]) / dz * (k == 0 || k == nz ? 2 : 1);
                }
        MIRROR(u, ) MIRROR(w, )
        for (int k = 0; k <= nz; k++)
            for (int i = 0; i <= nr; i++) v[AT(i, -1, k)] = nt > 1 ? -v[AT(i, 1, k)] : 0;
        OPEN(u)
        for (int j = -NG; j < nt + NG; j++)
            for (int k = 0; k <= nz; k++) w[AT(nr, j, k)] = w[AT(nr + 1, j, k)] = w[AT(nr - 1, j, k)];

        if (s == steps - (int)(0.5 / dt)) before = heat;
        if (!isfinite(heat)) {
            fprintf(stderr, "the flow became unstable: use a smaller dt\n");
            return 1;
        }
    }

    /* what leaves with the air, as a check on what the metal gave it */
    double gone = 0, fastest = 0, ledge = 0, under = 0;
    for (int j = 0; j < nt; j++)
        for (int i = 0; i < nr; i++) {
            for (int k = 0; k < nz; k++) fastest = fmax(fastest, w[AT(i, j, k)]);
            int o = AT(i, j, nz - 1);
            double r = r0 + (i + 0.5) * dr;
            if (m[o]) continue;
            gone += w[o + sk] * T[o] * r;
            if (r < 0.06985) { ledge += T[o] * r; under += r; } /* below the crown, which is wider */
        }
    gone *= dr * da * rho * cp * rise * (along ? 2 * fins : 2);
    double tall = tip - root, area = 2 * M_PI * root * len;
    if (along) area += fins * 2 * tall * len;
    if (rings) area += fins * 2 * M_PI * (tip * tip - root * root) + fins * thick * 2 * M_PI * (tip - root);
    printf("{\"watts\": %.4f, \"half_second_before\": %.4f, \"carried_off\": %.4f, \"area_cm2\": %.2f, \"h\": %.4f, "
           "\"fastest\": %.3f, \"ledge_K\": %.3f, \"cells\": [%d, %d, %d]}\n",
           heat, before, gone, 1e4 * area, heat / (area * rise), fastest, rise * ledge / under, nr, nt, nz);
    return 0;
}
