// What a real camera and real light add to the finished picture on a strong graphics card:
// shade where things touch or fold, and a soft background behind whatever is in focus.
import * as THREE from "./vendor/three.module.js";
import { FullScreenQuad, Pass } from "./vendor/Pass.js";

const VS = "varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }";
const DEPTH = `uniform sampler2D tDepth; uniform vec4 uCam; varying vec2 vUv; // near, far, half width and half height of the view one metre away
  float zAt(vec2 u){ float d = texture2D(tDepth, u).r; return uCam.x * uCam.y / (uCam.y - (uCam.y - uCam.x) * d); }
  vec3 at(vec2 u, float z){ return vec3((u * 2. - 1.) * uCam.zw * z, -z); }
  float grain(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(.06711056, .00583715)))); }`;
const shader = (fragmentShader, uniforms) => new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader, uniforms, depthTest: false, depthWrite: false });

export class Lens extends Pass {
  constructor(camera, depth) {
    super(); this.camera = camera; this.focus = 8; this.blur = 0; this.reach = 6; this.quad = new FullScreenQuad(); const u = v => ({ value: v }), cam = this.cam = u(new THREE.Vector4()), tDepth = this.depth = u(depth), px = this.px = u(new THREE.Vector2());
    const rt = () => new THREE.WebGLRenderTarget(4, 4, { depthBuffer: false, type: THREE.HalfFloatType, format: THREE.RGFormat }); this.a = rt(); this.b = rt();
    // Two sizes of shade: the hollow of a room corner, and the thin dark line where cloth lies on skin
    this.shade = shader(DEPTH + `uniform vec2 uPx;
      vec3 normalAt(vec2 u, vec3 P){ vec2 e = uPx; vec3 l = P - at(u - vec2(e.x, 0.), zAt(u - vec2(e.x, 0.))), r = at(u + vec2(e.x, 0.), zAt(u + vec2(e.x, 0.))) - P, d = P - at(u - vec2(0., e.y), zAt(u - vec2(0., e.y))), t = at(u + vec2(0., e.y), zAt(u + vec2(0., e.y))) - P;
        return normalize(cross(abs(l.z) < abs(r.z) ? l : r, abs(d.z) < abs(t.z) ? d : t)); }
      void main(){ float z = zAt(vUv); if (z > 40.) { gl_FragColor = vec4(1., z, 0., 1.); return; }
        vec3 P = at(vUv, z), N = normalAt(vUv, P); float turn = grain(gl_FragCoord.xy) * 6.2832, off = grain(gl_FragCoord.yx + 17.), sum = 0.; vec2 unit = .5 / (uCam.zw * z);
        for (int ring = 0; ring < 2; ring++) { float R = ring == 0 ? .42 : .075, s = 0.; const int N_ = 12;
          for (int i = 0; i < N_; i++) { float k = (float(i) + off) / float(N_), a = turn + float(i) * 2.39996; vec2 u = vUv + vec2(cos(a), sin(a)) * sqrt(k) * R * unit; if (u.x < 0. || u.y < 0. || u.x > 1. || u.y > 1.) continue;
            vec3 v = at(u, zAt(u)) - P; float d2 = dot(v, v); s += max(0., dot(N, v) / sqrt(d2 + 1e-7) - .10) * max(0., 1. - d2 / (R * R)); }
          sum += s / float(N_) * (ring == 0 ? 1.65 : 1.35); }
        gl_FragColor = vec4(clamp(1. - sum * smoothstep(40., 22., z), 0., 1.), z, 0., 1.); }`, { tDepth, uCam: cam, uPx: px });
    this.soften = shader(`uniform sampler2D tA; uniform vec2 uDir; varying vec2 vUv; void main(){ vec2 c = texture2D(tA, vUv).rg; float s = c.r, w = 1.; for (int i = -4; i <= 4; i++) { if (i == 0) continue; vec2 q = texture2D(tA, vUv + uDir * float(i)).rg; float k = exp(-float(i * i) * .09) * max(0., 1. - abs(q.g - c.g) / (.02 + c.g * .012)); s += q.r * k; w += k; } gl_FragColor = vec4(s / w, c.g, 0., 1.); }`, { tA: u(null), uDir: u(new THREE.Vector2()) });
    this.mix = shader(DEPTH + `uniform sampler2D tDiffuse, tA; uniform vec4 uLens; uniform vec2 uPx; // focus, reach, widest blur in pixels, strength of the shade
      vec3 lit(vec2 u){ vec3 c = min(texture2D(tDiffuse, u).rgb, vec3(60.)); float a = texture2D(tA, u).r, l = max(c.r, max(c.g, c.b)); a = mix(1., a, uLens.w * (1. - smoothstep(1.1, 2.8, l))); vec3 hue = c / max(l, 1e-4) * .55; return c * max(vec3(a), ((a * (2.0404 * hue - .3324) + (-4.7951 * hue + .6417)) * a + (2.7552 * hue + .6903)) * a); } // light that bounces out of a fold keeps the colour of the cloth
      float coc(float z){ return clamp((z - uLens.x - uLens.y * .25) / uLens.y, 0., 1.) * uLens.z + clamp((uLens.x * .62 - z) / (uLens.x * .5), 0., 1.) * uLens.z * .7; }
      void main(){ vec3 c = lit(vUv); if (uLens.z > .4) { float z = zAt(vUv), r = coc(z); if (r > .6) { vec3 s = c; float w = 1., t = grain(gl_FragCoord.xy) * 6.2832; for (int i = 1; i < 30; i++) { float k = sqrt(float(i) / 30.) * r, a = t + float(i) * 2.39996; vec2 u = vUv + vec2(cos(a), sin(a)) * k * uPx; float q = zAt(u), e = q < z - .4 ? smoothstep(k - 1.5, k, coc(q)) : 1.; s += lit(u) * e; w += e; } c = s / w; } }
        gl_FragColor = vec4(c, 1.); }`, { tDiffuse: u(null), tA: u(null), tDepth, uCam: cam, uPx: this.full = u(new THREE.Vector2()), uLens: this.lens = u(new THREE.Vector4()) });
  }
  setSize(w, h) { this.full.value.set(1 / w, 1 / h); this.tall = h; const x = Math.max(1, w >> 1), y = Math.max(1, h >> 1); this.a.setSize(x, y); this.b.setSize(x, y); this.px.value.set(1 / x, 1 / y); }
  draw(rd, m, to) { this.quad.material = m; rd.setRenderTarget(to); this.quad.render(rd); }
  render(rd, write, read) {
    const c = this.camera, t = Math.tan(c.fov * Math.PI / 360) / c.zoom; this.cam.value.set(c.near, c.far, t * c.aspect, t); const S = this.soften.uniforms, auto = rd.autoClear; rd.autoClear = false;
    this.draw(rd, this.shade, this.a); S.tA.value = this.a.texture; S.uDir.value.set(this.px.value.x, 0); this.draw(rd, this.soften, this.b); S.tA.value = this.b.texture; S.uDir.value.set(0, this.px.value.y); this.draw(rd, this.soften, this.a);
    this.lens.value.set(this.focus, this.reach, this.blur * this.tall * .006, .85); this.mix.uniforms.tDiffuse.value = read.texture; this.mix.uniforms.tA.value = this.a.texture; this.draw(rd, this.mix, this.renderToScreen ? null : write); rd.autoClear = auto;
  }
}
