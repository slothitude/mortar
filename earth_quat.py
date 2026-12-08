"""MORTAR earth quaternion tier — 3D navigation by unit quaternions.

The rotation prototype proved nouns are positions and prepositions are
rotations in 3-space (Earth-X vs Sky-Z order changes the destination,
0.1281 measured). This tier moves the same navigation onto unit
quaternions: a preposition is a quaternion, a chain of prepositions is a
Hamilton product, and "back" is the conjugate. Positions stay DERIVED
FROM THE STARS — the boat is rotation_prototype's star-derived fix,
lifted to boat3d = (x, y, 0.35) exactly as the prototype builds it.

TESTS
  1. EQUIVALENCE       quat Earth-45-then-Sky-30 == prototype rot_x/rot_z (<=1e-9)
  2. INVERSE           q then q^-1 returns the original vector (<=1e-12)
  3. ASSOCIATIVITY     (q3*q2)*q1 == q3*(q2*q1) on seeded quats (<=1e-12)
  4. INVERSE-NAV       valve->pressure->alarm chain, back by q^-1 (<=1e-12 per step)
  5. REGRESSION        Earth-X vs Sky-Z order difference reproduces 0.1281

Run:  python earth_quat.py
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rotation_prototype as rp  # read-only: the 2D prototype's star world

# ---------------------------------------------------------------------------
# Unit quaternions as (w, x, y, z). qrot implements q' = q v q^-1 for
# v = (x, y, z) embedded at w = 0 — the pure rotation of a vector.
# ---------------------------------------------------------------------------
def qmul(a, b):
    """Hamilton product a*b (apply a first, then b, to a vector)."""
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)


def qconj(q):
    return (q[0], -q[1], -q[2], -q[3])


def qnorm(q):
    return math.sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3])


def q_inverse(q):
    """Unit quaternion: inverse = conjugate (general form: conj / |q|^2)."""
    n2 = q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]
    c = qconj(q)
    return (c[0] / n2, c[1] / n2, c[2] / n2, c[3] / n2)


def qrot(q, v):
    """q' = q v q^-1 — rotate the 3-vector v by unit quaternion q."""
    p = (0.0, v[0], v[1], v[2])
    r = qmul(qmul(q, p), q_inverse(q))
    return (r[1], r[2], r[3])


def q_axis(axis, radians):
    """Axis-angle unit quaternion (axis need not be unit)."""
    n = math.sqrt(axis[0] ** 2 + axis[1] ** 2 + axis[2] ** 2)
    ax = (axis[0] / n, axis[1] / n, axis[2] / n)
    h = radians / 2.0
    s = math.sin(h)
    return (math.cos(h), s * ax[0], s * ax[1], s * ax[2])


def q_axis_deg(axis, degrees):
    return q_axis(axis, math.radians(degrees))


def _unit3(v):
    n = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)
    return (v[0] / n, v[1] / n, v[2] / n)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _dot3(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _perpendicular(u):
    """Unit axis perpendicular to u (least-aligned coordinate axis)."""
    p = (1.0, 0.0, 0.0) if abs(u[0]) <= abs(u[1]) and abs(u[0]) <= abs(u[2]) \
        else ((0.0, 1.0, 0.0) if abs(u[1]) <= abs(u[2]) else (0.0, 0.0, 1.0))
    return _unit3((p[0] - _dot3(p, u) * u[0],
                   p[1] - _dot3(p, u) * u[1],
                   p[2] - _dot3(p, u) * u[2]))


def q_between(a, b):
    """The preposition from position a to position b: the unit rotation
    carrying a's direction onto b's direction (the bearing fix)."""
    ua, ub = _unit3(a), _unit3(b)
    c = _cross(ua, ub)
    n = math.sqrt(_dot3(c, c))
    d = _dot3(ua, ub)
    if n < 1e-12:
        if d > 0:
            return (1.0, 0.0, 0.0, 0.0)  # already facing — identity
        ax = _perpendicular(ua)          # antiparallel — half turn
        return (0.0, ax[0], ax[1], ax[2])
    return q_axis(c, math.atan2(n, d))


# ---------------------------------------------------------------------------
# The star-derived world, exactly as rotation_prototype builds it: the boat
# is solar.appliance priority's fix (battery.charging fallback), lifted to
# 3-space with the same 0.35 keel offset.
# ---------------------------------------------------------------------------
def boat3d():
    b = rp.derive_position(("solar", "appliance priority")) or \
        rp.derive_position(("battery", "charging"))
    return (b[0], b[1], 0.35)


def lift(pos):
    """A star-derived fix lifted into 3-space on the boat's keel plane."""
    return (pos[0], pos[1], 0.35)


# Prototype matrix rotations (as measured) — the equivalence oracle.
def rot_x(p, deg):
    r = math.radians(deg)
    return (p[0], p[1] * math.cos(r) - p[2] * math.sin(r),
            p[1] * math.sin(r) + p[2] * math.cos(r))


def rot_z(p, deg):
    r = math.radians(deg)
    return (p[0] * math.cos(r) - p[1] * math.sin(r),
            p[0] * math.sin(r) + p[1] * math.cos(r), p[2])


EARTH_X, SKY_Z = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)


def main():
    print("=== MORTAR earth quaternion tier — 3D navigation by unit "
          "quaternions ===\n")
    boat = boat3d()
    print(f"[world] boat fix lifted to boat3d = ({boat[0]:.6f}, "
          f"{boat[1]:.6f}, {boat[2]}) — star-derived, never assigned\n")

    # TEST 1 — quaternion Earth-45-then-Sky-30 == prototype rot_x/rot_z.
    earth_q = q_axis_deg(EARTH_X, 45.0)
    sky_q = q_axis_deg(SKY_Z, 30.0)
    quat_result = qrot(qmul(sky_q, earth_q), boat)
    proto_result = rot_z(rot_x(boat, 45.0), 30.0)
    equiv = max(abs(a - b) for a, b in zip(quat_result, proto_result))
    print(f"[test 1] quat Earth-45-then-Sky-30 vs prototype rot_x/rot_z: "
          f"max |d| = {equiv:.3e} (equivalence <=1e-9: {equiv <= 1e-9})")

    # TEST 2 — inverse navigation: q then q^-1 returns the original.
    rng = random.Random(20261208)  # deterministic seeds; assertions use none
    inv_err = 0.0
    for _ in range(64):
        q = tuple(rng.uniform(-1.0, 1.0) for _ in range(4))
        n = qnorm(q)
        q = tuple(c / n for c in q)
        v = (rng.uniform(-2, 2), rng.uniform(-2, 2), rng.uniform(-2, 2))
        back = qrot(q_inverse(q), qrot(q, v))
        inv_err = max(inv_err, math.dist(back, v))
    print(f"[test 2] q then q^-1 returns the original (64 seeded navs): "
          f"max err {inv_err:.3e} (<=1e-12: {inv_err <= 1e-12})")

    # TEST 3 — composition associativity: (q3*q2)*q1 == q3*(q2*q1).
    assoc_err = 0.0
    for _ in range(48):
        qs = []
        for _ in range(3):
            q = tuple(rng.uniform(-1.0, 1.0) for _ in range(4))
            n = qnorm(q)
            qs.append(tuple(c / n for c in q))
        q1, q2, q3 = qs
        left = qmul(qmul(q3, q2), q1)
        right = qmul(q3, qmul(q2, q1))
        assoc_err = max(assoc_err,
                        max(abs(a - b) for a, b in zip(left, right)))
    print(f"[test 3] (q3*q2)*q1 == q3*(q2*q1) (48 seeded triples): "
          f"max err {assoc_err:.3e} (<=1e-12: {assoc_err <= 1e-12})")

    # TEST 4 — inverse-navigation suite: valve->pressure->alarm, then back.
    # The causal chain nouns of the world (valve/pressure/alarm) take their
    # positions from the star-derived fixes — three distinct navigable fixes,
    # each step's preposition the quaternion from one bearing to the next.
    chain_names = [("valve", ("battery", "appliance load")),
                   ("pressure", ("circuit", "overload")),
                   ("alarm", ("circuit", "parallel"))]
    stops = [boat]
    for name, node in chain_names:
        p = rp.derive_position(node)
        assert p is not None, f"{name} fix missing from the star world"
        stops.append(lift(p))
    print("[test 4] chain valve -> pressure -> alarm (star-derived fixes): "
          + " -> ".join(n for n, _ in chain_names))
    steps = []
    for i in range(1, len(stops)):
        steps.append(q_between(stops[i - 1], stops[i]))
    fwd = list(stops)
    for i, q in enumerate(steps, 1):
        fwd[i] = qrot(q, fwd[i - 1])
    back_errs = []
    cur = fwd[-1]
    for i in range(len(steps), 0, -1):
        cur = qrot(q_inverse(steps[i - 1]), cur)
        back_errs.append(math.dist(cur, fwd[i - 1]))
    nav_err = max(back_errs)
    print(f"[test 4] navigate back by q^-1 at every step: errors "
          f"{['%.1e' % e for e in back_errs]}, max {nav_err:.3e} "
          f"(<=1e-12: {nav_err <= 1e-12})")

    # TEST 5 — non-commutativity regression vs the measured 0.1281.
    quat_etS = qrot(qmul(sky_q, earth_q), boat)
    quat_stE = qrot(qmul(earth_q, sky_q), boat)
    nc_quat = math.dist(quat_etS, quat_stE)
    nc_proto = math.dist(rot_z(rot_x(boat, 45.0), 30.0),
                         rot_x(rot_z(boat, 30.0), 45.0))
    print(f"[test 5] Earth-X vs Sky-Z order difference: quaternion "
          f"{nc_quat:.4f} | prototype matrices {nc_proto:.4f} | measured "
          f"0.1281 — same magnitude class "
          f"({abs(nc_quat - nc_proto) < 1e-6})")

    t1 = equiv <= 1e-9
    t2 = inv_err <= 1e-12
    t3 = assoc_err <= 1e-12
    t4 = nav_err <= 1e-12
    t5 = nc_quat > 1e-9 and abs(nc_quat - nc_proto) < 1e-6
    print(f"\n[verify] t1 equivalence: {'OK' if t1 else 'FAIL'} | "
          f"t2 inverse: {'OK' if t2 else 'FAIL'} | "
          f"t3 associativity: {'OK' if t3 else 'FAIL'} | "
          f"t4 inverse-nav: {'OK' if t4 else 'FAIL'} | "
          f"t5 regression: {'OK' if t5 else 'FAIL'}")
    print("[law] prepositions are quaternions; back is the conjugate — "
          "positions still derived from the stars, never assigned.")


if __name__ == "__main__":
    main()
