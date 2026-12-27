// The mirror that is an eye: a bronze frame made in Blender and a glass that shows the arena as it really stands
// before it. It opens and closes like an eye, an iris can form in it, and it can crack.
import * as THREE from "./vendor/three.module.js";
import { NOISE, clamp, v3 } from "./fx.js";
import { part } from "./look.js";
import * as World from "./world.js";

const VERT = "uniform mat4 uPM; varying vec2 vP; varying vec4 vR; varying vec3 vN, vV; void main(){ vP = position.xy; vR = uPM * vec4(position, 1.); vec4 q = modelViewMatrix * vec4(position, 1.); vN = normalMatrix * vec3(0., 0., 1.); vV = -q.xyz; gl_Position = projectionMatrix * q; }";
const FRAG = NOISE + `uniform sampler2D tR; uniform float uT, uOpen, uIris, uCrack, uHas; uniform vec3 uC; varying vec2 vP; varying vec4 vR; varying vec3 vN, vV;
  float cell(vec2 p){ vec2 i = floor(p), f = fract(p); float a = 9., b = 9.; for (int y = -1; y < 2; y++) for (int x = -1; x < 2; x++) { vec2 g = vec2(float(x), float(y)), h = fract(sin(vec2(dot(i + g, vec2(127.1, 311.7)), dot(i + g, vec2(269.5, 183.3)))) * 43758.5); float d = length(g + h - f); if (d < a) { b = a; a = d; } else if (d < b) b = d; } return b - a; }
  void main(){ vec2 p = vP / .82; float r = length(p), a = atan(p.y, p.x); if (r > 1.) discard;
    float crack = 0.; vec2 off = vec2(0.); if (uCrack > .01) { vec2 q = vec2(a * 2.2, log(r + .06) * 2.2); float e = cell(q); crack = smoothstep(.09, .0, e) * smoothstep(uCrack * 1.4, uCrack * 1.4 - .3, r); off = (fract(sin(floor(q) * 91.7) * 437.5) - .5) * .06 * uCrack; }
    // silver: the world in front of it, a little cold, with slow ripples while it wakes
    float rip = sin(r * 34. - uT * 9.) * (1. - uOpen) * .012; vec3 c; if (uHas > .5) c = texture2D(tR, vR.xy / vR.w + off + p * rip).rgb * vec3(.94, 1.02, 1.10) + vec3(.004, .007, .012); else { float h = p.y * .5 + .5 + .06 * sn(vec3(p * 2., uT * .2)); c = mix(vec3(.05, .06, .09), vec3(.42, .50, .62), smoothstep(.25, 1., h)) + vec3(.5) * smoothstep(.10, .0, abs(fract((p.x + p.y * .6) * .5 - uT * .16) - .5) - .05) * .5; }
    c *= 1. - .45 * smoothstep(.80, 1., r); c += vec3(.55, .65, .8) * .10 * smoothstep(.30, .0, abs(p.x * .8 + p.y - .75));
    // iris: eight blades around whoever stands in the pupil
    if (uIris > .01) { float in_ = mix(1.02, .47, uIris), k = smoothstep(in_ - .02, in_ + .025, r) * smoothstep(1., .95, r); float fib = .5 + .5 * sn(vec3(cos(a) * 9., sin(a) * 9., r * 2.6 - uT * .4)), s = a * 1.27324 + (r - in_) * 2.3 + uT * .25, bl = abs(fract(s) - .5) * 2., line = smoothstep(.90, .99, bl);
      vec3 q = uC * (.16 + .55 * fib * fib) * (1.25 - .75 * smoothstep(in_, 1., r)) * (.55 + .45 * smoothstep(0., .8, bl)); q += uC * line * 1.1 + mix(uC, vec3(1., .85, .6), .6) * 2.0 * exp(-pow((r - in_ - .02) / .022, 2.)) + uC * .9 * exp(-pow((r - .90) / .018, 2.)); c = mix(c, q, k * smoothstep(0., .25, uIris)); c = mix(c, c * 1.12 + uC * .035, (1. - k) * uIris); }
    c += crack * vec3(1.5, 1.35, 1.3); c *= 1. - .25 * uCrack * step(crack, .1);
    // lids of engraved bronze
    float o = clamp(uOpen, 0., 1.), w = sqrt(max(0., 1. - p.x * p.x)), lim = mix(1. - p.x * p.x, w, o) * o * 1.06, d = abs(p.y) - lim; if (d > 0. && o < .995) { vec3 N = normalize(vec3(p.x * .7, p.y * .7 + sign(p.y) * .15, .85)); float l = pow(max(0., dot(N, normalize(vec3(-.35, .75, .6)))), 1.5), g = smoothstep(.55, 1., abs(sin((abs(p.y) - lim) * 46. + abs(p.x) * 3.))); c = mix(vec3(.10, .045, .025), vec3(.52, .30, .12), l) * (.55 + .45 * g) + vec3(1., .8, .45) * pow(l, 14.) * .8; c = mix(c, uC * 1.4 + vec3(.5, .3, .1), smoothstep(.050, .012, d) * (.35 + .65 * step(.01, o))); }
    else c *= smoothstep(-.005, -.10, d) * .55 + .45;
    gl_FragColor = vec4(c, 1.); }`;

let target = null, busy = false;
const PL = new THREE.Plane(), nrm = v3(), at = v3(), eye = v3(), q4 = new THREE.Vector4(), clip = new THREE.Vector4(), look = v3(), rot = new THREE.Matrix4();
/* live: draw a true reflection. One picture is shared, so only the mirror in the scene of the moment should ask for it. */
export function makeMirror({ size = 1, live = false, c = "#ff2a1c", mat = null } = {}) {
  const g = new THREE.Group(), body = new THREE.Group(), cam = new THREE.PerspectiveCamera(), PM = new THREE.Matrix4(), u = { tR: { value: null }, uPM: { value: PM }, uT: World.state.uT, uOpen: { value: 0 }, uIris: { value: 0 }, uCrack: { value: 0 }, uHas: { value: 0 }, uC: { value: new THREE.Color(c) } };
  const glass = new THREE.Mesh(new THREE.CircleGeometry(.82, 72), new THREE.ShaderMaterial({ uniforms: u, vertexShader: VERT, fragmentShader: FRAG })); glass.position.z = .034; glass.frustumCulled = false; body.add(glass); body.scale.setScalar(size); g.add(body);
  part("relics").then(p => { const f = p.userData.all.find(x => x.name === "Mirror"); if (!f || g.userData.gone) return; const m = new THREE.Mesh(f, mat); m.userData.shared = true; m.castShadow = true; body.add(m); }).catch(() => {});
  if (live) glass.onBeforeRender = (R, scene, camera) => {
    if (busy) return; nrm.set(0, 0, 1).transformDirection(glass.matrixWorld); glass.getWorldPosition(at); camera.getWorldPosition(eye); if (nrm.dot(look.subVectors(eye, at)) <= 0) return; // seen from behind
    target ||= new THREE.WebGLRenderTarget(1024, 1024, { type: THREE.HalfFloatType, samples: 4 }); PL.setFromNormalAndCoplanarPoint(nrm, at);
    cam.position.copy(eye).addScaledVector(nrm, -2 * PL.distanceToPoint(eye)); look.set(0, 0, -1).applyMatrix4(rot.extractRotation(camera.matrixWorld)).add(eye); look.addScaledVector(nrm, -2 * PL.distanceToPoint(look)); cam.up.set(0, 1, 0).applyMatrix4(rot).reflect(nrm); cam.lookAt(look); cam.near = camera.near; cam.far = camera.far; cam.updateMatrixWorld(); cam.projectionMatrix.copy(camera.projectionMatrix);
    PM.set(.5, 0, 0, .5, 0, .5, 0, .5, 0, 0, .5, .5, 0, 0, 0, 1).multiply(cam.projectionMatrix).multiply(cam.matrixWorldInverse).multiply(glass.matrixWorld);
    PL.applyMatrix4(cam.matrixWorldInverse); clip.set(PL.normal.x, PL.normal.y, PL.normal.z, PL.constant); const P = cam.projectionMatrix, e = P.elements; q4.set((Math.sign(clip.x) + e[8]) / e[0], (Math.sign(clip.y) + e[9]) / e[5], -1, (1 + e[10]) / e[14]); clip.multiplyScalar(2 / clip.dot(q4)); e[2] = clip.x; e[6] = clip.y; e[10] = clip.z + 1; e[14] = clip.w; // nothing from behind the glass may show in it
    const rt = R.getRenderTarget(), sh = R.shadowMap.autoUpdate; busy = true; glass.visible = false; R.shadowMap.autoUpdate = false; R.setRenderTarget(target); R.clear(); R.render(scene, cam); R.setRenderTarget(rt); R.shadowMap.autoUpdate = sh; glass.visible = true; busy = false; u.tR.value = target.texture; u.uHas.value = 1;
  };
  g.userData.u = u; g.userData.eye = (open, iris, crack) => { u.uOpen.value = clamp(open, 0, 1); if (iris !== undefined) u.uIris.value = clamp(iris, 0, 1); if (crack !== undefined) u.uCrack.value = clamp(crack, 0, 1); }; return g;
}
