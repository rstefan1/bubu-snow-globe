/**
 * @file Draws the globe with plain WebGL 1, so that old phones and laptops can do it too.
 *
 * The fragment shaders use only mediump: old phones have nothing better there.
 *
 * All the light in the village was computed by Blender and saved in two pictures (the day and the
 * lamps); here they are only mixed. The glass is one square with a thin edge. The room and the
 * table are ordinary pictures under this canvas (see stage.js), so only the area of the globe is
 * ever redrawn.
 *
 * Space of the picture: cm, x to the right, y up along the picture, z towards the viewer, with the
 * point the camera looks at in the origin. The numbers are those of tools/render/rig.py.
 */

import { GLASS, MIDDLE } from './snow.js';
import { turn } from './math.js';

export const DISTANCE = 75;
export const AIM = 7;
const PITCH = 9 * Math.PI / 180;
const COS = Math.cos(PITCH), SIN = Math.sin(PITCH);
/** Height of the snow in the globe above the table; the middle of the glass is MIDDLE above it. */
export const FOOT = 2.8;
/** Middle of the glass above the table, when the globe stands. */
export const CENTER = FOOT + MIDDLE;

const COMMON = `
precision highp float;
uniform vec4 frame;      // scale x, y and offset x, y of the canvas
vec4 project(vec3 p) {
  float w = 1.0 - p.z / ${DISTANCE.toFixed(1)};
  return vec4(p.xy * frame.xy + frame.zw * w, -p.z / 16.0, w);
}`;

const SOLID_V = `${COMMON}
attribute vec3 spot; attribute vec2 look; attribute vec3 normal; attribute float phase; attribute vec2 place;
uniform mat3 pose; uniform vec3 middle; uniform float size, lift, lens;
varying vec2 uv; varying vec2 kind; varying vec3 n; varying float twinkle; varying float deep;
void main() {
  vec3 p = pose * vec3(spot.x * size, spot.y * size + lift, spot.z * size);
  // The water and the curved glass enlarge what is in the middle, but not the edge of the snow.
  float far = dot(p.xy, p.xy) / ${(GLASS * GLASS).toFixed(3)};
  p.xy *= 1.0 + lens * max(0.0, 1.0 - far) * smoothstep(0.0, 2.2, spot.y * size);
  p += middle;
  uv = place; kind = look; n = pose * normal; twinkle = phase * 6.283; deep = clamp(0.5 - p.z * 0.09, 0.0, 1.0);
  gl_Position = project(p);
}`;

const SOLID_F = `
precision mediump float;
uniform sampler2D day, lamps, mirror;
uniform float evening, time, haze, shiny, gain;
uniform vec3 dusk;
varying vec2 uv; varying vec2 kind; varying vec3 n; varying float twinkle; varying float deep;
void main() {
  vec3 m = normalize(n);
  vec3 a = texture2D(day, uv).rgb; a *= a;
  vec3 b = texture2D(lamps, uv).rgb; b *= b;
  // The light of the room stays in its place while the globe turns.
  float side = 0.86 + 0.26 * dot(m, vec3(-0.45, 0.62, 0.64));
  float glow = step(0.95, kind.y);
  vec3 daylight = a * gain * side * mix(vec3(1.27, 1.23, 1.18), dusk, evening);
  vec3 lit = b * mix(0.05, 2.4, evening);
  vec3 color = daylight + lit * (1.0 - glow) + glow * mix(a * 0.55, b * 1.5, evening);
  float small = step(0.01, kind.y) * (1.0 - glow);
  color += small * a * (0.35 + 0.65 * evening) * (1.1 + 0.9 * sin(time + twinkle));
  vec3 r = reflect(vec3(0.0, 0.0, -1.0), m);
  vec2 at = vec2(0.5 + atan(r.x, -r.z) * 0.1592, 0.5 - asin(clamp(r.y, -1.0, 1.0)) * 0.3183);
  vec3 seen = texture2D(mirror, at).rgb; seen *= seen;
  float rim = pow(1.0 - max(0.0, m.z), 3.0);
  color += seen * kind.x * shiny * (0.10 + 0.5 * rim) * mix(1.0, 0.3, evening);
  color = mix(color, mix(vec3(0.62, 0.74, 0.86), vec3(0.06, 0.09, 0.17), evening), haze * deep);
  gl_FragColor = vec4(sqrt(color), 1.0);
}`;

const GLASS_V = `${COMMON}
attribute vec2 corner; uniform vec3 middle; varying vec2 at;
void main() { at = corner * 1.03; gl_Position = project(middle + vec3(at * ${GLASS.toFixed(2)}, 0.0)); }`;

/** Behind the village: the room seen upside down through the ball of water. */
const BACK_F = `
precision mediump float;
uniform sampler2D room; uniform float evening; varying vec2 at;
void main() {
  float r2 = dot(at, at);
  if (r2 > 1.0) discard;
  float z = sqrt(1.0 - r2);
  vec2 q = 0.5 - at * (0.30 + 0.20 * (1.0 - z)) * vec2(1.0, -1.0);
  vec3 c = texture2D(room, q).rgb; c *= c;
  // Snowy air: brighter near the hills, deeper above.
  float up = clamp(at.y * 0.5 + 0.55, 0.0, 1.0);
  vec3 air = mix(mix(vec3(0.60, 0.70, 0.80), vec3(0.16, 0.30, 0.50), up), mix(vec3(0.07, 0.10, 0.20), vec3(0.008, 0.016, 0.05), up), evening);
  c = mix(c, air, 0.93);
  // The moon, with its seas and a soft light around it.
  if (evening > 0.0) {
    vec2 m = (at - vec2(0.54, 0.44)) / 0.155;
    float d = length(m);
    float sea = smoothstep(0.5, 0.1, length(m - vec2(-0.3, 0.25))) + smoothstep(0.35, 0.05, length(m - vec2(0.35, 0.4))) + smoothstep(0.4, 0.1, length(m - vec2(0.1, -0.4)));
    vec3 moon = vec3(1.0, 0.94, 0.76) * (0.92 - 0.16 * sea) * (1.0 - 0.18 * d * d);
    c += vec3(0.32, 0.36, 0.46) * 0.42 * evening * max(0.0, 1.0 - d * 0.36) * max(0.0, 1.0 - d * 0.36);
    c = mix(c, moon, evening * (1.0 - smoothstep(0.94, 1.03, d)));
  }
  c *= 0.45 + 0.55 * smoothstep(0.0, 0.42, z);
  gl_FragColor = vec4(sqrt(c), 1.0);
}`;

const SLEIGH_V = `${COMMON}
attribute vec2 corner; uniform vec3 middle; uniform vec4 flight; varying vec2 at, uv;
void main() {
  uv = vec2(corner.x, -corner.y) * 0.5 + 0.5;
  // flight: place in the glass, then the cosine and the sine of the lean; the picture is 2.55 : 1.
  vec2 p = corner * vec2(0.33, 0.33 / 2.55);
  at = flight.xy + vec2(p.x * flight.z - p.y * flight.w, p.x * flight.w + p.y * flight.z);
  gl_Position = project(middle + vec3(at * ${GLASS.toFixed(2)}, 0.0));
}`;

const SLEIGH_F = `
precision mediump float;
uniform sampler2D picture; uniform float evening; varying vec2 at, uv;
void main() {
  gl_FragColor = texture2D(picture, uv) * evening * (1.0 - smoothstep(0.88, 0.96, length(at)));
}`;

/**
 * In front of everything: only a thin edge that says "glass". There are no reflections on purpose:
 * the eyes must go to the village.
 */
const FRONT_F = `
precision mediump float;
uniform float evening; uniform vec3 up; varying vec2 at;
void main() {
  float r = length(at);
  float edge = 1.0 - smoothstep(0.985, 1.005, r);
  if (edge <= 0.0) discard;
  float z = sqrt(max(0.0, 1.0 - r * r));
  // The lower part of the ball is hidden in the wooden foot.
  if (dot(vec3(at, z), up) < -${(MIDDLE / GLASS).toFixed(4)}) discard;
  float dark = 0.34 * pow(1.0 - z, 4.0);
  float line = smoothstep(0.945, 0.98, r) * (1.0 - smoothstep(0.98, 1.0, r));
  float light = line * (0.16 + 0.22 * max(0.0, dot(at, vec2(-0.6, 0.8)))) * mix(1.0, 0.55, evening);
  gl_FragColor = vec4(vec3(0.92, 0.96, 1.0) * light, max(light, dark)) * edge;
}`;

const FLAKE_V = `${COMMON}
attribute vec3 spot; attribute vec4 style;
uniform mat3 pose; uniform vec3 middle; uniform float scale;
varying vec4 tone;
void main() {
  vec3 p = pose * vec3(spot.x, spot.y - ${MIDDLE.toFixed(2)}, spot.z);
  float far = dot(p.xy, p.xy) / ${(GLASS * GLASS).toFixed(3)};
  p.xy *= 1.0 + 0.13 * max(0.0, 1.0 - far) * smoothstep(0.0, 2.2, spot.y);
  p += middle;
  gl_Position = project(p);
  gl_Position.z -= 0.004;
  float s = style.w * scale / gl_Position.w;
  // A flake smaller than a pixel and a half is drawn fainter, not smaller.
  gl_PointSize = max(s, 1.6);
  tone = vec4(style.rgb, min(1.0, s / 1.6) * (0.72 + 0.28 * clamp(p.z * 0.2 + 0.6, 0.0, 1.0)));
}`;

const FLAKE_F = `
precision mediump float;
uniform float evening; varying vec4 tone;
void main() {
  vec2 d = gl_PointCoord - 0.5;
  float a = smoothstep(0.5, 0.22, length(d)) * tone.a;
  vec3 c = tone.rgb * mix(1.0, 0.80, evening);
  gl_FragColor = vec4(c * a, a);
}`;

const SHADOW_V = `${COMMON}
attribute vec2 corner; uniform vec3 middle; uniform vec3 across, along; varying vec2 at;
void main() { at = corner; gl_Position = project(middle + across * corner.x + along * corner.y); }`;

/** The shadow on the cloth: dark under the foot, long and soft away from the lamp. */
const SHADOW_F = `
precision mediump float;
uniform float evening, high; varying vec2 at;
void main() {
  vec2 p = at * vec2(15.0, 11.0);
  float near = 1.0 - smoothstep(4.6 - high, 6.0 + high * 1.6, length(p));
  vec2 q = p - vec2(4.6 + high, 1.6);
  float soft = 1.0 - smoothstep(2.0, 8.0 + high, length(q * vec2(0.80, 1.45)));
  float a = max(near * (0.72 - 0.10 * high), soft * 0.46 * mix(1.0, 0.45, evening));
  a *= 1.0 - smoothstep(0.8, 1.0, max(abs(at.x), abs(at.y)));
  gl_FragColor = vec4(0.0, 0.0, 0.0, a);
}`;

function program(gl, vertex, fragment) {
  const result = gl.createProgram();
  [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]].forEach(([kind, source]) => {
    const part = gl.createShader(kind);
    gl.shaderSource(part, source);
    gl.compileShader(part);
    if (!gl.getShaderParameter(part, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(gl.getShaderInfoLog(part));
    gl.attachShader(result, part);
  });
  gl.linkProgram(result);
  if (!gl.getProgramParameter(result, gl.LINK_STATUS) && !gl.isContextLost()) throw new Error(gl.getProgramInfoLog(result));
  const names = { id: result };
  for (let i = gl.getProgramParameter(result, gl.ACTIVE_UNIFORMS) - 1; i >= 0; i--) {
    const { name } = gl.getActiveUniform(result, i);
    names[name] = gl.getUniformLocation(result, name);
  }
  for (let i = gl.getProgramParameter(result, gl.ACTIVE_ATTRIBUTES) - 1; i >= 0; i--) {
    const { name } = gl.getActiveAttrib(result, i);
    names['@' + name] = gl.getAttribLocation(result, name);
  }
  return names;
}

/** Asks on another canvas, because the answer decides how the real one is opened. */
function drawnByProcessor() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1;
  const gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
  if (!gl) return false;
  const names = gl.getExtension('WEBGL_debug_renderer_info');
  const name = String(gl.getParameter(names ? names.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  const end = gl.getExtension('WEBGL_lose_context');
  if (end) end.loseContext();
  return /swiftshader|llvmpipe|softpipe|software|basic render/i.test(name);
}

export class Globe {
  /**
   * @param {HTMLCanvasElement} canvas
   * @param {boolean} plain  without smooth edges, for a device that was too slow before
   */
  constructor(canvas, plain) {
    this.canvas = canvas;
    const wishes = { alpha: true, premultipliedAlpha: true, antialias: true, depth: true, stencil: false, powerPreference: 'default' };
    const open = more => {
      const all = Object.assign({}, wishes, more);
      return canvas.getContext('webgl', all) || canvas.getContext('experimental-webgl', all);
    };
    /** No graphics card: the processor draws, so everything must be lighter. */
    this.slow = drawnByProcessor();
    const gl = open({ antialias: !this.slow && !plain });
    if (!gl) throw new Error('WebGL is missing');
    /** The graphics of phones and tablets from before about 2015, such as the first iPad Air. */
    this.old = gl.getParameter(gl.MAX_TEXTURE_SIZE) <= 4096;
    this.gl = gl;
    this.solid = program(gl, SOLID_V, SOLID_F);
    this.back = program(gl, GLASS_V, BACK_F);
    this.front = program(gl, GLASS_V, FRONT_F);
    this.santa = program(gl, SLEIGH_V, SLEIGH_F);
    this.flake = program(gl, FLAKE_V, FLAKE_F);
    this.shadow = program(gl, SHADOW_V, SHADOW_F);
    this.square = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.square);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    this.flakeSpots = gl.createBuffer();
    this.flakeStyles = gl.createBuffer();
    this.textures = {};
    this.models = {};
    this.frame = new Float32Array(4);
    this.middle = new Float32Array(3);
    this.ground = new Float32Array(3);
    this.up = new Float32Array(3);
    /** Which figurines are shown, in the order of the groups of the model. */
    this.shown = [];
    this.evening = 0;
    /** @type {{x: number, y: number, lean: number}|null} the sleigh in the sky, in radii of the glass */
    this.sleigh = null;
    this.pixels = 1;
    gl.clearColor(0, 0, 0, 0);
  }

  /** @param {string} name @param {TexImageSource} picture @param {boolean} [around] repeats to the sides
   *  @param {boolean} [clear] has transparent parts */
  addTexture(name, picture, around, clear) {
    const gl = this.gl;
    if (this.textures[name]) gl.deleteTexture(this.textures[name]);
    const texture = this.textures[name] = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    const kind = clear ? gl.RGBA : gl.RGB;
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, Boolean(clear));
    gl.texImage2D(gl.TEXTURE_2D, 0, kind, kind, gl.UNSIGNED_BYTE, picture);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, around ? gl.REPEAT : gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    const sharp = gl.getExtension('EXT_texture_filter_anisotropic');
    if (sharp && !around) gl.texParameterf(gl.TEXTURE_2D, sharp.TEXTURE_MAX_ANISOTROPY_EXT, 4);
  }

  /** The files made by tools/render/village.py; the layout is described there, at `export`. */
  addModel(name, data) {
    const gl = this.gl;
    const view = new DataView(data);
    const vertices = view.getUint32(0, true), indices = view.getUint32(4, true);
    const before = this.models[name];
    if (before) {
      gl.deleteBuffer(before.vertices);
      gl.deleteBuffer(before.indices);
    }
    const model = { size: view.getFloat32(8, true), groups: [], vertices: gl.createBuffer(), indices: gl.createBuffer() };
    const groups = view.getUint32(12, true);
    let at = 16;
    for (let i = 0; i < groups; i++, at += 8) model.groups.push([view.getUint32(at, true), view.getUint32(at + 4, true)]);
    gl.bindBuffer(gl.ARRAY_BUFFER, model.vertices);
    gl.bufferData(gl.ARRAY_BUFFER, new Uint8Array(data, at, vertices * 16), gl.STATIC_DRAW);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, model.indices);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint8Array(data, at + vertices * 16, indices * 2), gl.STATIC_DRAW);
    this.models[name] = model;
  }

  /** @param {import('./snow.js').Snow} snow @param {number[][]} shades */
  setFlakes(snow, shades) {
    const gl = this.gl, styles = new Float32Array(snow.capacity * 4);
    for (let i = 0; i < snow.capacity; i++) {
      const shade = shades[i % shades.length];
      styles.set(shade, i * 4);
      styles[i * 4 + 3] = 0.05 + 0.06 * Math.pow((i * 0.618) % 1, 1.6);
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, this.flakeStyles);
    gl.bufferData(gl.ARRAY_BUFFER, styles, gl.STATIC_DRAW);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.flakeSpots);
    gl.bufferData(gl.ARRAY_BUFFER, snow.spots.byteLength, gl.DYNAMIC_DRAW);
  }

  /**
   * @param {number} width, height  of the canvas, in CSS pixels
   * @param {number} density  canvas pixels for a CSS pixel
   * @param {number} scale  CSS pixels for a cm
   * @param {number} x, y  the point the camera looks at, from the top left of the canvas, CSS pixels
   */
  resize(width, height, density, scale, x, y) {
    const w = Math.max(1, Math.round(width * density)), h = Math.max(1, Math.round(height * density));
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.canvas.width = w;
      this.canvas.height = h;
    }
    this.pixels = scale * density;
    this.frame[0] = 2 * scale / width;
    this.frame[1] = 2 * scale / height;
    this.frame[2] = 2 * x / width - 1;
    this.frame[3] = 1 - 2 * y / height;
  }

  use(names) {
    const gl = this.gl;
    gl.useProgram(names.id);
    gl.uniform4fv(names.frame, this.frame);
    if (names.evening) gl.uniform1f(names.evening, this.evening);
    if (names.middle) gl.uniform3fv(names.middle, this.middle);
  }

  bind(unit, name, place) {
    const gl = this.gl;
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, this.textures[name]);
    gl.uniform1i(place, unit);
  }

  attribute(place, count, kind, fair, stride, offset) {
    if (place === undefined || place < 0) return;
    this.gl.enableVertexAttribArray(place);
    this.gl.vertexAttribPointer(place, count, kind, fair, stride, offset);
  }

  /** @param {boolean[]|null} shown  groups to draw */
  drawModel(name, day, lamps, lift, lens, haze, shiny, shown) {
    const gl = this.gl, model = this.models[name], names = this.solid;
    this.bind(0, day, names.day);
    this.bind(1, lamps, names.lamps);
    gl.uniform1f(names.size, model.size);
    gl.uniform1f(names.lift, lift);
    gl.uniform1f(names.lens, lens);
    gl.uniform1f(names.haze, haze);
    gl.uniform1f(names.shiny, shiny);
    gl.bindBuffer(gl.ARRAY_BUFFER, model.vertices);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, model.indices);
    this.attribute(names['@spot'], 3, gl.SHORT, true, 16, 0);
    this.attribute(names['@look'], 2, gl.UNSIGNED_BYTE, true, 16, 6);
    this.attribute(names['@normal'], 3, gl.BYTE, true, 16, 8);
    this.attribute(names['@phase'], 1, gl.UNSIGNED_BYTE, true, 16, 11);
    this.attribute(names['@place'], 2, gl.UNSIGNED_SHORT, true, 16, 12);
    for (let i = 0; i < model.groups.length; i++) {
      if (!shown || shown[i]) gl.drawElements(gl.TRIANGLES, model.groups[i][1], gl.UNSIGNED_SHORT, model.groups[i][0] * 2);
    }
  }

  drawSquare(names) {
    const gl = this.gl;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.square);
    this.attribute(names['@corner'], 2, gl.FLOAT, false, 8, 0);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }

  drawBase(pose) {
    const gl = this.gl;
    this.startSolid(pose);
    gl.enable(gl.DEPTH_TEST);
    gl.uniform1f(this.solid.gain, 2.1);
    gl.uniform3f(this.solid.dusk, 0.34, 0.26, 0.22);
    this.drawModel('base', 'base', 'black', -CENTER, 0, 0, 0.22, null);
  }

  startSolid(pose, time) {
    this.use(this.solid);
    this.gl.uniformMatrix3fv(this.solid.pose, false, pose);
    this.bind(2, 'mirror', this.solid.mirror);
    if (time !== undefined) this.gl.uniform1f(this.solid.time, time * 2.6 % (2 * Math.PI));
  }

  /**
   * @param {Float32Array} pose  rotation of the globe, in the space of the room
   * @param {number} x, lift  place of the globe, cm from where it stands
   * @param {number} raised  cm between the table and the lowest part of the globe
   * @param {number} away  cm further from the viewer
   * @param {import('./snow.js').Snow} snow
   * @param {number} time  seconds, for the twinkling lamps
   */
  draw(pose, x, lift, raised, away, snow, time) {
    const gl = this.gl, middle = this.middle, up = this.up;
    const seen = this.seen || (this.seen = new Float32Array(9));
    // The camera looks a little from above: turn the room towards it.
    for (let c = 0; c < 9; c += 3) {
      seen[c] = pose[c];
      seen[c + 1] = pose[c + 1] * COS - pose[c + 2] * SIN;
      seen[c + 2] = pose[c + 1] * SIN + pose[c + 2] * COS;
    }
    const high = CENTER - AIM + lift;
    middle[0] = x;
    middle[1] = high * COS;
    middle[2] = high * SIN - away;
    turn(up, seen, 0, 1, 0);

    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.depthMask(true);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

    gl.disable(gl.DEPTH_TEST);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    this.use(this.shadow);
    const ground = this.ground;
    ground[0] = x; ground[1] = -AIM * COS; ground[2] = -AIM * SIN;
    gl.uniform3fv(this.shadow.middle, ground);
    gl.uniform3f(this.shadow.across, 15, 0, 0);
    gl.uniform3f(this.shadow.along, 0, 11 * SIN, -11 * COS);
    gl.uniform1f(this.shadow.high, Math.min(3, raised * 2.5));
    this.drawSquare(this.shadow);

    gl.disable(gl.BLEND);
    const footNear = up[2] < 0;     // the wooden foot is between the glass and the viewer
    if (!footNear) this.drawBase(seen);

    gl.enable(gl.DEPTH_TEST);
    gl.depthMask(false);
    this.use(this.back);
    this.bind(0, 'room', this.back.room);
    this.drawSquare(this.back);
    if (this.sleigh && this.textures.sleigh) {
      const { x: sx, y: sy, lean } = this.sleigh;
      gl.disable(gl.DEPTH_TEST);
      gl.enable(gl.BLEND);
      this.use(this.santa);
      this.bind(0, 'sleigh', this.santa.picture);
      gl.uniform4f(this.santa.flight, sx, sy, Math.cos(lean), Math.sin(lean));
      this.drawSquare(this.santa);
      gl.disable(gl.BLEND);
      gl.enable(gl.DEPTH_TEST);
    }
    gl.depthMask(true);

    this.startSolid(seen, time);
    gl.uniform1f(this.solid.gain, 1);
    gl.uniform3f(this.solid.dusk, 0.115, 0.15, 0.27);
    this.drawModel('scene', 'sceneDay', 'sceneLamps', 0.06 - MIDDLE, 0.13, 0.13, 0.15, null);
    if (this.shown.some(Boolean)) this.drawModel('extras', 'extrasDay', 'extrasLamps', 0.06 - MIDDLE, 0.13, 0.05, 0.4, this.shown);

    gl.enable(gl.BLEND);
    gl.depthMask(false);
    const names = this.flake;
    this.use(names);
    gl.uniformMatrix3fv(names.pose, false, seen);
    gl.uniform1f(names.scale, this.pixels);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.flakeSpots);
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, snow.spots);
    this.attribute(names['@spot'], 3, gl.FLOAT, false, 12, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.flakeStyles);
    this.attribute(names['@style'], 4, gl.FLOAT, false, 16, 0);
    gl.drawArrays(gl.POINTS, 0, snow.count);

    gl.disable(gl.DEPTH_TEST);
    this.use(this.front);
    gl.uniform3fv(this.front.up, up);
    this.drawSquare(this.front);

    gl.depthMask(true);
    if (footNear) {
      gl.disable(gl.BLEND);
      this.drawBase(seen);
    }
  }
}
