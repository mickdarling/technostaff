"""Small dense solvers: Gaussian elimination and robust Levenberg-Marquardt."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence


def solve_linear(a: Sequence[Sequence[float]], b: Sequence[float]) -> list[float]:
    """Solve ``a x = b`` by Gaussian elimination with partial pivoting."""
    n = len(b)
    m = [list(row) + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-300:
            raise ValueError("singular system")
        m[col], m[piv] = m[piv], m[col]
        pivot_row = m[col]
        for r in range(col + 1, n):
            f = m[r][col] / pivot_row[col]
            if f:
                row = m[r]
                for c in range(col, n + 1):
                    row[c] -= f * pivot_row[c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][c] * x[c] for c in range(r + 1, n))) / m[r][r]
    return x


def levenberg_marquardt(
    residuals: Callable[[list[float]], list[float]],
    x0: Sequence[float],
    steps: Sequence[float],
    prior_sigma: Sequence[float] | None = None,
    cauchy: float | None = None,
    prior_mean: Sequence[float] | None = None,
    iterations: int = 20,
    tol: float = 1e-10,
) -> tuple[list[float], float]:
    """Minimise ``sum rho(r_i(x)^2)`` with optional Gaussian priors.

    ``steps`` are per-parameter forward-difference steps. ``cauchy`` is the
    Cauchy-loss scale in residual units; ``None`` means plain least squares.
    Priors are centred on ``prior_mean`` (default ``x0``). They keep a weakly
    observable direction at its build tolerance instead of letting it drift.
    Returns ``(x, cost)``.
    """
    centre = list(x0 if prior_mean is None else prior_mean)
    n = len(centre)
    info = [0.0] * n if prior_sigma is None else [1.0 / (s * s) for s in prior_sigma]

    def cost_of(r: list[float], x: list[float]) -> float:
        if cauchy is None:
            data = sum(v * v for v in r)
        else:
            c2 = cauchy * cauchy
            data = sum(c2 * math.log1p(v * v / c2) for v in r)
        return data + sum(info[i] * (x[i] - centre[i]) ** 2 for i in range(n))

    x = list(x0)
    r = residuals(x)
    cost, lam = cost_of(r, x), 1e-3
    for _ in range(iterations):
        w = [1.0] * len(r) if cauchy is None else [1.0 / (1.0 + (v / cauchy) ** 2) for v in r]
        columns = []
        for j in range(n):
            xp = list(x)
            xp[j] += steps[j]
            columns.append([(b - a) / steps[j] for a, b in zip(r, residuals(xp))])
        jtj = [[0.0] * n for _ in range(n)]
        jtr = [0.0] * n
        # A parameter that touches few residuals leaves the rest of its column at zero: skip those.
        where = [[k for k, c in enumerate(column) if c] for column in columns]
        for i in range(n):
            weighted = [wi * ci for wi, ci in zip(w, columns[i])]
            for j in range(i, n):
                some, column = min(where[i], where[j], key=len), columns[j]
                jtj[i][j] = jtj[j][i] = (sum(weighted[k] * column[k] for k in some) if 3 * len(some) < len(r) else
                                         sum(a * b for a, b in zip(weighted, column)))
            jtr[i] = sum(a * b for a, b in zip(weighted, r)) + info[i] * (x[i] - centre[i])
            jtj[i][i] += info[i]
        gain = 0.0
        for _ in range(8):
            damped = [
                [jtj[i][j] + (lam * jtj[i][i] + 1e-300 if i == j else 0.0) for j in range(n)]
                for i in range(n)
            ]
            step = solve_linear(damped, [-g for g in jtr])
            x_new = [a + b for a, b in zip(x, step)]
            r_new = residuals(x_new)
            cost_new = cost_of(r_new, x_new)
            if cost_new < cost:
                gain = cost - cost_new
                x, r, cost, lam = x_new, r_new, cost_new, max(lam * 0.2, 1e-12)
                break
            lam *= 6.0
        if gain <= tol * cost:
            break
    return x, cost
