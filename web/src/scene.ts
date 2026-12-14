import * as T from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'

export type Model = {
  name: string
  dtype: string
  bundled: boolean
  layers: number
  width: number
  hidden: number
  parameters: number
  bytes: number
  revision: string
}
export type View = {
  pointSize: number
  brightness: number
  isolate: boolean
  grid: boolean
  flat: boolean
  spin: boolean
}
export const defaults: View = {
  pointSize: 1,
  brightness: 1,
  isolate: false,
  grid: true,
  flat: false,
  spin: false,
}

export function createScene(
  el: HTMLDivElement,
  data: Float32Array,
  width: number,
  select: (id: number) => void,
  setZoom: (val: number) => void,
) {
  const renderer = new T.WebGLRenderer({
    alpha: true,
    antialias: true,
    powerPreference: 'high-performance',
  })
  const canvas = renderer.domElement
  el.append(canvas)
  const scene = new T.Scene()
  const camera = new T.PerspectiveCamera(36, 1, 0.05, 60)
  const controls = new OrbitControls(camera, canvas)
  controls.enablePan = false
  controls.rotateSpeed = 0.62
  controls.autoRotateSpeed = 0.7
  controls.zoomSpeed = 0.72
  const geom = new T.BufferGeometry()
  const xyz = new Float32Array((data.length / 4) * 3)
  const flags = new T.BufferAttribute(new Float32Array(data.length / 4), 1)
  for (let i = 0; i < flags.count; i++) xyz.set(data.subarray(i * 4, i * 4 + 3), i * 3)
  geom.setAttribute('position', new T.BufferAttribute(xyz, 3))
  geom.setAttribute('focus', flags)
  const uniforms = {
    size: { value: 1 },
    intensity: { value: 1 },
    orbit: { value: 5 },
    only: { value: false },
    planar: { value: false },
    pixels: { value: 1 },
    glow: { value: false },
  }
  const pointsMat = new T.ShaderMaterial({
    uniforms,
    transparent: true,
    depthWrite: false,
    depthTest: false,
    blending: T.AdditiveBlending,
    vertexShader: `
      attribute float focus;
      uniform float size,orbit,pixels;
      uniform bool only,planar,glow;
      varying float depth,seed,sel;
      void main(){
        vec3 p=position;
        if(planar) p.z=0.;
        vec4 mv=modelViewMatrix*vec4(p,1.);
        gl_Position=projectionMatrix*mv;
        seed=fract(sin(dot(position,vec3(31.17,71.73,45.1)))*1592.78);
        depth=clamp(.48+(length(cameraPosition)+mv.z)*.42,0.,1.);
        sel=focus;
        float z=clamp(orbit/-mv.z,.63,2.4);
        float s=mix(.92,4.0,pow(seed,2.4))*(.72+.65*depth);
        if(sel>0.)s=sel>1.?13.:11.;
        if(glow)s=sel>1.?128.:105.;
        gl_PointSize=pixels*size*s*z;
        if((only||glow)&&sel==0.) gl_Position=vec4(3.,3.,3.,1.);
      }
    `,
    fragmentShader: `
      uniform float intensity;
      uniform bool glow;
      varying float depth,seed,sel;
      void main(){
        vec2 p=gl_PointCoord*2.-1.;
        float r=dot(p,p);
        if(r>1.) discard;
        float falloff=1.-smoothstep(.15,1.,r);
        if(glow){
          gl_FragColor=vec4(.02,1.,.27,exp(-r*6.2)*(sel>1.?.56:.45));
        }else if(sel>0.){
          gl_FragColor=vec4(.14,1.,.35,falloff*(.55+.45*seed));
        }else{
          float a=(.08+.30*seed)*(.32+1.10*depth*depth)*intensity;
          gl_FragColor=vec4(mix(vec3(.25,.39,.60),vec3(.64,.81,1.),seed*depth),falloff*a);
        }
      }
    `,
  })
  const cloud = new T.Points(geom, pointsMat)
  const haloMat = pointsMat.clone()
  haloMat.uniforms = { ...uniforms, glow: { value: true } }
  const halo = new T.Points(geom, haloMat)
  scene.add(cloud, halo)
  const gridMat = new T.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: T.DoubleSide,
    vertexShader: `varying vec3 world;
      void main(){world=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);}`,
    fragmentShader: `varying vec3 world;
      void main(){
        vec2 p=world.xz*2.35;
        vec2 a=abs(fract(p-.5)-.5)/fwidth(p);
        float line=1.-min(min(a.x,a.y),1.);
        gl_FragColor=vec4(.35,.52,.67,line*.14*(1.-smoothstep(1.,4.8,length(world.xz))));
      }`,
  })
  const floor = new T.Mesh(new T.PlaneGeometry(16, 16), gridMat)
  floor.rotation.x = -Math.PI / 2
  floor.position.y = -1.42
  floor.renderOrder = -2
  scene.add(floor)
  let view = defaults,
    distance = 5,
    current: number[] = [],
    frame = 0,
    zoom = 1
  const markers: HTMLButtonElement[] = []
  const tip = document.createElement('div')
  tip.className = 'point-tip'
  tip.hidden = true
  el.append(tip)
  let hoverTimer = 0
  function dismiss() {
    window.clearTimeout(hoverTimer)
    tip.hidden = true
  }
  function draw() {
    dismiss()
    renderer.render(scene, camera)
    current.forEach((id, i) => {
      const p = new T.Vector3(xyz[id * 3], xyz[id * 3 + 1], view.flat ? 0 : xyz[id * 3 + 2]).project(
        camera,
      )
      const marker = markers[i]
      marker.style.left = (p.x + 1) * 50 + '%'
      marker.style.top = (1 - p.y) * 50 + '%'
      marker.hidden = Math.abs(p.z) > 1
    })
    const ratio = distance / camera.position.length()
    if (Math.round(100 * ratio) !== Math.round(100 * zoom)) setZoom(Math.round(100 * ratio))
    zoom = ratio
  }
  function home() {
    camera.position
      .copy(view.flat ? new T.Vector3(0, 0, 1) : new T.Vector3(0.13, 0.21, 1))
      .setLength(distance)
    controls.target.set(0, 0, 0)
    controls.update()
    draw()
  }
  function resize() {
    const w = el.clientWidth,
      h = el.clientHeight
    if (!w || !h) return
    const ratio = Math.min(window.devicePixelRatio, 2)
    renderer.setPixelRatio(ratio)
    renderer.setSize(w, h)
    uniforms.pixels.value = ratio * Math.max(0.48, Math.min(1.6, w / 1100, h / 740))
    camera.aspect = w / h
    camera.updateProjectionMatrix()
    distance = Math.max(4.85, 6.35 / camera.aspect)
    uniforms.orbit.value = distance
    controls.minDistance = distance / 4
    controls.maxDistance = distance * 2
    if (!camera.position.length()) home()
    else camera.position.setLength(distance / zoom)
    controls.update()
    draw()
  }
  let last = 0
  function loop(now: number) {
    frame = 0
    if (!controls.autoRotate) return
    if (now - last > 30) {
      controls.update(Math.min((now - last) / 1000, 0.06))
      last = now
    }
    frame = requestAnimationFrame(loop)
  }
  function update(v: View, selection: number[]) {
    const reset = v.flat !== view.flat
    view = v
    floor.visible = v.grid && !v.flat
    uniforms.size.value = v.pointSize
    uniforms.intensity.value = v.brightness
    uniforms.planar.value = v.flat
    uniforms.only.value = v.isolate
    flags.array.fill(0)
    current = selection
    markers.splice(0).forEach((button) => button.remove())
    for (const id of selection) {
      flags.setX(id, 2)
      const marker = document.createElement('button')
      marker.className = 'ring'
      marker.title = 'MLP ' + Math.floor(id / width) + ' · #' + (id % width)
      marker.onclick = () => select(id)
      markers.push(marker)
      el.append(marker)
    }
    flags.needsUpdate = true
    controls.enableRotate = !v.flat
    controls.autoRotate = v.spin && !v.flat
    if (controls.autoRotate && !frame) frame = requestAnimationFrame(loop)
    if (reset) home()
    else draw()
  }
  let start = [0, 0]
  canvas.onpointerdown = (e) => {
    dismiss()
    start = [e.clientX, e.clientY]
  }
  canvas.onpointerleave = dismiss
  canvas.onpointermove = (e) => {
    dismiss()
    if (e.buttons || e.pointerType !== 'mouse' || controls.autoRotate) return
    const x = e.offsetX,
      y = e.offsetY
    hoverTimer = window.setTimeout(() => {
      const id = closest(x, y)
      if (id < 0) return
      tip.textContent =
        'MLP ' +
        String(Math.floor(id / width)).padStart(2, '0') +
        '   #' +
        (id % width) +
        '  ·  L₂ ' +
        data[4 * id + 3].toFixed(4)
      tip.hidden = false
      tip.style.left = Math.min(x + 15, el.clientWidth - tip.offsetWidth - 8) + 'px'
      tip.style.top = Math.max(y - 44, 8) + 'px'
    }, 160)
  }
  function closest(x: number, y: number) {
    const mat = new T.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)
    const p = new T.Vector3()
    let nearest = -1,
      threshold = 100
    for (let i = 0; i < flags.count; i++) {
      if (view.isolate && !flags.getX(i)) continue
      p.set(xyz[i * 3], xyz[i * 3 + 1], view.flat ? 0 : xyz[i * 3 + 2]).applyMatrix4(mat)
      if (Math.abs(p.z) > 1) continue
      const d =
        ((p.x + 1) * el.clientWidth * 0.5 - x) ** 2 + ((1 - p.y) * el.clientHeight * 0.5 - y) ** 2
      if (d < threshold) {
        threshold = d
        nearest = i
      }
    }
    return nearest
  }
  canvas.onclick = (e) => {
    if (Math.hypot(start[0] - e.clientX, start[1] - e.clientY) > 4) return
    const nearest = closest(e.offsetX, e.offsetY)
    if (nearest >= 0) select(nearest)
  }
  const observer = new ResizeObserver(resize)
  observer.observe(el)
  resize()
  controls.addEventListener('change', draw)
  return {
    update,
    home,
    scale(factor: number) {
      camera.position.multiplyScalar(1 / factor)
      controls.update()
    },
    destroy() {
      observer.disconnect()
      dismiss()
      tip.remove()
      cancelAnimationFrame(frame)
      controls.dispose()
      geom.dispose()
      pointsMat.dispose()
      haloMat.dispose()
      floor.geometry.dispose()
      gridMat.dispose()
      renderer.dispose()
      canvas.remove()
      markers.forEach((b) => b.remove())
    },
  }
}
