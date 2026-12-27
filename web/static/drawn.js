// The drawn look of the companions: clean colours in two or three tones instead of soft light, and an ink line around them.
// It extends the light of the standard materials, so it has to be loaded before the first one is made. A material asks for it with TOON.
import * as THREE from "./vendor/three.module.js";
import { Pass, FullScreenQuad } from "./vendor/Pass.js";

const C = THREE.ShaderChunk;
// metal is painted too: it keeps part of its own colour and gets hard reflections on top
C.lights_physical_fragment = "#ifdef TOON\nfloat ironT = metalnessFactor; metalnessFactor *= .45;\ndiffuseColor.rgb = pow(max(diffuseColor.rgb, vec3(0.)), vec3(.78));\n#endif\n" + C.lights_physical_fragment;
C.lights_fragment_end += `
#ifdef TOON
{ vec3 D = material.diffuseContribution, E = reflectedLight.directDiffuse * PI / max(D, vec3(.004)); float key = 1.;
  #if NUM_DIR_LIGHTS > 0
    key = max(max(directionalLights[0].color.r, max(directionalLights[0].color.g, directionalLights[0].color.b)), .05);
  #endif
  float e = max(E.r, max(E.g, E.b)), n = e / key, w = clamp(fwidth(n) * .8, .012, .10); vec3 hue = E / max(e, 1e-3);
  
  float edge = .20; vec3 shade = vec3(1.28, 1.30, 1.46);
  float lit = smoothstep(edge - w, edge + w, n), high = smoothstep(.80 - w, .80 + w, n), flash = smoothstep(1.35, 1.6, n);
  reflectedLight.directDiffuse = D * hue * key * RECIPROCAL_PI * (.60 * lit + .13 * high + .45 * flash);
  reflectedLight.indirectDiffuse *= mix(shade, vec3(1.12), lit);
  float s = max(reflectedLight.directSpecular.r, max(reflectedLight.directSpecular.g, reflectedLight.directSpecular.b)) / key, sw = clamp(fwidth(s), .01, .2), r = smoothstep(.75, .25, roughnessFactor), l = dot(reflectedLight.indirectSpecular, vec3(.3, .55, .15)), lw = clamp(fwidth(l), .008, .1);
  reflectedLight.directSpecular = hue * key * smoothstep(.22 - sw, .22 + sw, s) * mix(vec3(.10) * r, diffuseColor.rgb * .30 + .06, ironT);
  reflectedLight.indirectSpecular = mix(reflectedLight.indirectSpecular * .18, diffuseColor.rgb * (.30 * smoothstep(.09 - lw, .09 + lw, l) + .55 * smoothstep(.30 - lw, .30 + lw, l)), ironT); }
#endif
`;

// Shadows without grain: more looks at the map in a fixed pattern instead of a few in a random one
{ const key = "shadowmap_pars_fragment", a = C[key].indexOf("float phi = interleavedGradientNoise"), b = C[key].indexOf(") * 0.2;", a);
  if (a > 0 && b > 0) C[key] = C[key].slice(0, a) + `
    #ifdef LITE
      const int LOOKS = 5;
    #else
      const int LOOKS = 14;
    #endif
    shadow = 0.; for (int i = 0; i < LOOKS; i++) shadow += texture(shadowMap, vec3(shadowCoord.xy + vogelDiskSample(i, LOOKS, 0.) * radius * 1.35, shadowCoord.z)); shadow /= float(LOOKS);` + C[key].slice(b + 8); }

/* Ink lines from the depth of the picture. The alpha of a surface says what it is: .5 to .9 is the number of a drawn
   material, so that a belt stands out from a coat even where they touch. Everything else gets no line. */
export class Lines extends Pass {
  constructor(camera) {
    super(); this.camera = camera; this.width = 1; this.u = { tDiffuse: { value: null }, tDepth: { value: null }, uPx: { value: new THREE.Vector2() }, uNF: { value: new THREE.Vector2() } };
    this.quad = new FullScreenQuad(new THREE.ShaderMaterial({ uniforms: this.u, depthTest: false, depthWrite: false, vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }", fragmentShader: `
      uniform sampler2D tDiffuse; uniform highp sampler2D tDepth; uniform vec2 uPx, uNF; varying vec2 vUv;
      float iz(vec2 u){ return (uNF.y - texture2D(tDepth, u).r * (uNF.y - uNF.x)) / (uNF.x * uNF.y); } // one over the distance: straight on every flat surface
      float pure(float a){ return step(abs(fract(a * 50. + .5) - .5), .12); } // not a mixture of two numbers on an edge
      void main(){ vec4 c = texture2D(tDiffuse, vUv); float o = iz(vUv), best = o, tag = c.a, far = 0., id = 0., lo = c.a, hi = c.a; vec3 close = c.rgb;
        for (int k = 0; k < 4; k++) { vec2 d = (k == 0 ? vec2(1., 0.) : k == 1 ? vec2(0., 1.) : k == 2 ? vec2(.72, .72) : vec2(.72, -.72)) * uPx; float a = iz(vUv + d), b = iz(vUv - d); vec4 A = texture2D(tDiffuse, vUv + d), B = texture2D(tDiffuse, vUv - d); far = max(far, a + b - 2. * o);
          if (a > best) { best = a; tag = A.a; close = A.rgb; } if (b > best) { best = b; tag = B.a; close = B.rgb; } lo = min(lo, min(A.a, B.a)); hi = max(hi, max(A.a, B.a)); id = max(id, smoothstep(.008, .018, abs(A.a - B.a)) * pure(A.a) * pure(B.a)); }
        id *= step(.45, lo) * step(hi, .95);
        float z = 1. / best, gap = far * z * z, t = .010 + z * .0020, line = max(smoothstep(t, t * 2.2, gap), id * .80 * smoothstep(20., 11., z)) * step(.45, tag) * step(tag, .95) * smoothstep(48., 26., z);
        line *= 1. - smoothstep(1.3, 2.6, max(c.r, max(c.g, c.b))); gl_FragColor = vec4(mix(c.rgb, close * .07 + vec3(.006, .005, .010), line * .94), 1.); }` }));
  }
  setSize(w, h) { const k = Math.max(1, h / 1080 * 1.5) * this.width; this.u.uPx.value.set(k / w, k / h); }
  render(rd, write, read) { this.u.tDiffuse.value = read.texture; this.u.uNF.value.set(this.camera.near, this.camera.far); rd.setRenderTarget(this.renderToScreen ? null : write); this.quad.render(rd); }
}
