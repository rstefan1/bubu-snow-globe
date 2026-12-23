/**
 * @file The little 3D arithmetic needed by the globe. Rotations are 3 x 3 matrices kept in
 * Float32Array(9), column after column, as WebGL wants them. Every function writes in `out`, so
 * nothing is allocated while the globe moves.
 */

/** out = turn around Z (roll) * turn around X (tilt) * turn around Y (yaw). */
export function rotation(out, yaw, tilt, roll) {
  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  const cx = Math.cos(tilt), sx = Math.sin(tilt);
  const cz = Math.cos(roll), sz = Math.sin(roll);
  out[0] = cz * cy - sz * sx * sy; out[1] = sz * cy + cz * sx * sy; out[2] = -cx * sy;
  out[3] = -sz * cx;               out[4] = cz * cx;                out[5] = sx;
  out[6] = cz * sy + sz * sx * cy; out[7] = sz * sy - cz * sx * cy; out[8] = cx * cy;
  return out;
}

/** out = m * (x, y, z) */
export function turn(out, m, x, y, z) {
  out[0] = m[0] * x + m[3] * y + m[6] * z;
  out[1] = m[1] * x + m[4] * y + m[7] * z;
  out[2] = m[2] * x + m[5] * y + m[8] * z;
  return out;
}

/** out = inverse of m * (x, y, z); the inverse of a rotation is its transpose. */
export function turnBack(out, m, x, y, z) {
  out[0] = m[0] * x + m[1] * y + m[2] * z;
  out[1] = m[3] * x + m[4] * y + m[5] * z;
  out[2] = m[6] * x + m[7] * y + m[8] * z;
  return out;
}

/** out = transpose(a) * b */
export function between(out, a, b) {
  for (let c = 0; c < 3; c++) {
    for (let r = 0; r < 3; r++) {
      out[c * 3 + r] = a[r * 3] * b[c * 3] + a[r * 3 + 1] * b[c * 3 + 1] + a[r * 3 + 2] * b[c * 3 + 2];
    }
  }
  return out;
}

export const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

/** 0 below a, 1 above b, soft between them. */
export function ease(a, b, value) {
  const t = clamp((value - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
}
