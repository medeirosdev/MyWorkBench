// Vista 3D: peça clara com arestas escuras sobre a mesa, Z para cima, coordenadas reais do modelo.
// Também faz a escolha por clique: ponto numa face (ou na mesa), arestas e faces.
import * as THREE from './vendor/three.module.js';
import { OrbitControls } from './vendor/OrbitControls.js';

const DIRECOES = { iso: [1, -1.1, 0.85], frente: [0, -1, 0], topo: [0, -0.0001, 1], lado: [1, 0, 0] };
const EIXOS = [
  { n: 'X', v: new THREE.Vector3(1, 0, 0), c: '#F2706B' },
  { n: 'Y', v: new THREE.Vector3(0, 1, 0), c: '#5FD08F' },
  { n: 'Z', v: new THREE.Vector3(0, 0, 1), c: '#6AA8FF' },
];
const BRASA = 0xff7a2f;

function prefixos(ns) {
  const p = [0];
  for (const n of ns) p.push(p[p.length - 1] + n);
  return p;
}
function indiceDe(pref, i) {            // em qual faixa cai o item i
  let lo = 0, hi = pref.length - 2;
  while (lo < hi) {
    const m = (lo + hi + 1) >> 1;
    if (pref[m] <= i) lo = m; else hi = m - 1;
  }
  return lo;
}

export class Vista {
  constructor(canvas, gizmo, mesa = [220, 220]) {
    this.canvas = canvas;
    this.gizmo = gizmo;
    this.vista = 'iso';
    this.modo = null;               // null | 'ponto' | 'face' | 'arestas' | 'faces'
    this.aoEscolher = () => {};
    this.escolhidas = [];           // pontos (arestas ou faces) já escolhidos, para destacar

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setClearColor(0x101114);
    this.cena = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(28, 1, 0.5, 20000);
    this.camera.up.set(0, 0, 1);
    this.cena.add(this.camera);
    this.cena.add(new THREE.HemisphereLight(0xffffff, 0x30333a, 1.5).translateZ(1));
    const chave = new THREE.DirectionalLight(0xffffff, 1.9);
    chave.position.set(-0.6, 0.9, 1);
    this.camera.add(chave);
    const recorte = new THREE.DirectionalLight(0xffffff, 0.35);
    recorte.position.set(1, -0.5, -0.4);
    this.camera.add(recorte);

    this.controles = new OrbitControls(this.camera, canvas);
    this.controles.enableDamping = true;
    this.controles.dampingFactor = 0.14;
    this.controles.screenSpacePanning = true;

    this.cena.add(this._mesa(mesa));
    this.grupo = new THREE.Group();
    this.cena.add(this.grupo);
    this.destaques = new THREE.Group();
    this.cena.add(this.destaques);

    this.matPeca = new THREE.MeshStandardMaterial({ color: 0xd9dde3, roughness: 0.55, metalness: 0,
      polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
    this.matAresta = new THREE.LineBasicMaterial({ color: 0x0b0c0e });
    this.matFace = new THREE.MeshBasicMaterial({ color: BRASA, transparent: true, opacity: 0.28, depthTest: true,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
    this.matLinha = new THREE.LineBasicMaterial({ color: BRASA, depthTest: false });
    this.marcador = new THREE.Mesh(new THREE.RingGeometry(1.4, 2.0, 32),
      new THREE.MeshBasicMaterial({ color: BRASA, side: THREE.DoubleSide, depthTest: false }));
    this.marcador.visible = false;
    this.marcador.renderOrder = 10;
    this.cena.add(this.marcador);

    this.raio = new THREE.Raycaster();
    this.plano = new THREE.Plane(new THREE.Vector3(0, 0, 1), 0);
    this._apertou = null;
    canvas.addEventListener('pointerdown', (e) => { this._apertou = [e.clientX, e.clientY]; });
    canvas.addEventListener('pointermove', (e) => this._mover(e));
    canvas.addEventListener('pointerleave', () => this._limparHover());
    canvas.addEventListener('pointerup', (e) => {
      if (!this._apertou || e.button !== 0) return;
      const d = Math.hypot(e.clientX - this._apertou[0], e.clientY - this._apertou[1]);
      this._apertou = null;
      if (d < 5) this._clicar(e);
    });

    this._anim = null;
    this._ultimoQuat = new THREE.Quaternion(2, 0, 0, 0);
    new ResizeObserver(() => this._redimensionar()).observe(canvas.parentElement);
    this._redimensionar();
    this.camera.position.set(140, -150, 120);
    this.renderer.setAnimationLoop(() => this._quadro());
  }

  _mesa([mx, my]) {
    const g = new THREE.Group();
    const fino = [], forte = [];
    for (let x = -mx / 2; x <= mx / 2 + 1e-6; x += 10) (Math.abs(x) < 1e-6 ? forte : fino).push(x, -my / 2, 0, x, my / 2, 0);
    for (let y = -my / 2; y <= my / 2 + 1e-6; y += 10) (Math.abs(y) < 1e-6 ? forte : fino).push(-mx / 2, y, 0, mx / 2, y, 0);
    const linhas = (arr, cor) => {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(arr, 3));
      return new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color: cor }));
    };
    const b = [-mx / 2, -my / 2, 0, mx / 2, -my / 2, 0, mx / 2, -my / 2, 0, mx / 2, my / 2, 0,
      mx / 2, my / 2, 0, -mx / 2, my / 2, 0, -mx / 2, my / 2, 0, -mx / 2, -my / 2, 0];
    g.add(linhas(fino, 0x1b1d21), linhas(forte, 0x2a2d33), linhas(b, 0x33363c));
    g.position.z = -0.02;
    return g;
  }

  definirMalha(malha, { reenquadrar = false } = {}) {
    for (const f of [...this.grupo.children]) { f.geometry.dispose(); this.grupo.remove(f); }
    this.malha = malha;
    this.caixa = null;
    if (malha) {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(malha.posicoes, 3));
      geo.setIndex(malha.indices);
      geo.computeVertexNormals();
      geo.computeBoundingBox();
      const ar = new THREE.BufferGeometry();
      ar.setAttribute('position', new THREE.Float32BufferAttribute(malha.arestas, 3));
      this.objPeca = new THREE.Mesh(geo, this.matPeca);
      this.objArestas = new THREE.LineSegments(ar, this.matAresta);
      this.grupo.add(this.objPeca, this.objArestas);
      this.caixa = geo.boundingBox;
      this.prefFaces = prefixos(malha.faces_n);
      this.prefArestas = prefixos(malha.arestas_n);
    } else {
      this.objPeca = this.objArestas = null;
    }
    this._desenharEscolhidas();
    if (reenquadrar) this.enquadrar(this.vista, false);
  }

  definirModo(modo, escolhidas = []) {
    this.modo = modo;
    this.escolhidas = escolhidas;
    this.canvas.style.cursor = modo ? 'crosshair' : '';
    this._limparHover();
    this._desenharEscolhidas();
  }

  // ---------- escolha por clique
  _alvo(e) {
    const r = this.canvas.getBoundingClientRect();
    const ndc = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    this.raio.setFromCamera(ndc, this.camera);
    if (this.modo === 'arestas') {
      if (!this.objArestas) return null;
      this.raio.params.Line.threshold = this.camera.position.distanceTo(this.controles.target) * 0.008;
      const hit = this.raio.intersectObject(this.objArestas)[0];
      if (!hit) return null;
      const aresta = indiceDe(this.prefArestas, Math.floor(hit.index / 2));
      const m = this.malha.arestas_meio;
      return { tipo: 'aresta', aresta, ponto: [m[aresta * 3], m[aresta * 3 + 1], m[aresta * 3 + 2]] };
    }
    const hit = this.objPeca ? this.raio.intersectObject(this.objPeca)[0] : null;
    if (hit) {
      const n = hit.face.normal.clone().normalize();
      return { tipo: 'face', face: indiceDe(this.prefFaces, hit.faceIndex), ponto: hit.point.toArray(), normal: n.toArray() };
    }
    if (this.modo === 'ponto') {
      const p = new THREE.Vector3();
      if (this.raio.ray.intersectPlane(this.plano, p)) return { tipo: 'mesa', ponto: p.toArray(), normal: [0, 0, 1] };
    }
    return null;
  }

  _mover(e) {
    if (!this.modo) return;
    const a = this._alvo(e);
    this._limparHover();
    if (!a) return;
    if (a.tipo === 'aresta') this._hoverAresta = this._linhasAresta(a.aresta, 0.55);
    else {
      if (a.tipo === 'face' && this.modo !== 'ponto') this._hoverFace = this._faceMalha(a.face);
      if (this.modo === 'ponto' || this.modo === 'face') {
        const n = new THREE.Vector3(...a.normal);
        this.marcador.position.set(...a.ponto).addScaledVector(n, 0.05);
        this.marcador.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), n);
        const s = this.camera.position.distanceTo(this.controles.target) / 220;
        this.marcador.scale.setScalar(Math.max(0.4, s));
        this.marcador.visible = true;
      }
    }
  }

  _clicar(e) {
    if (!this.modo) return;
    const a = this._alvo(e);
    if (!a) return;
    if (this.modo === 'face' && a.tipo !== 'face') return;
    this.aoEscolher(a);
  }

  _limparHover() {
    this.marcador.visible = false;
    for (const k of ['_hoverFace', '_hoverAresta']) {
      if (this[k]) { this.destaques.remove(this[k]); this[k].geometry.dispose(); this[k] = null; }
    }
  }

  _faceMalha(face) {
    const ini = this.prefFaces[face] * 3, fim = this.prefFaces[face + 1] * 3;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', this.objPeca.geometry.getAttribute('position'));
    geo.setIndex(this.malha.indices.slice(ini, fim));
    const m = new THREE.Mesh(geo, this.matFace);
    this.destaques.add(m);
    return m;
  }

  _linhasAresta(aresta, opacidade = 1) {
    const ini = this.prefArestas[aresta] * 6, fim = this.prefArestas[aresta + 1] * 6;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(this.malha.arestas.slice(ini, fim), 3));
    const mat = opacidade < 1 ? new THREE.LineBasicMaterial({ color: BRASA, transparent: true, opacity: opacidade, depthTest: false }) : this.matLinha;
    const l = new THREE.LineSegments(geo, mat);
    l.renderOrder = 5;
    this.destaques.add(l);
    return l;
  }

  _desenharEscolhidas() {
    for (const o of this._escolhidasObj || []) { this.destaques.remove(o); o.geometry.dispose(); }
    this._escolhidasObj = [];
    if (!this.malha || !this.escolhidas.length) return;
    const perto = (lista, p) => {
      let melhor = -1, dmin = 1.0;
      for (let i = 0; i < lista.length / 3; i++) {
        const d = Math.hypot(lista[i * 3] - p[0], lista[i * 3 + 1] - p[1], lista[i * 3 + 2] - p[2]);
        if (d < dmin) { dmin = d; melhor = i; }
      }
      return melhor;
    };
    if (this.modo === 'arestas') {
      for (const p of this.escolhidas) {
        const i = perto(this.malha.arestas_meio, p);
        if (i >= 0) this._escolhidasObj.push(this._linhasAresta(i));
      }
    } else if (this.modo === 'faces') {
      // faces: destaca a face cujo triângulo contém o ponto mais próximo (aproximação pelo centro dos triângulos)
      const pos = this.malha.posicoes, idx = this.malha.indices;
      for (const p of this.escolhidas) {
        let melhor = -1, dmin = Infinity;
        for (let t = 0; t < idx.length / 3; t++) {
          let cx = 0, cy = 0, cz = 0;
          for (let k = 0; k < 3; k++) { const v = idx[t * 3 + k] * 3; cx += pos[v]; cy += pos[v + 1]; cz += pos[v + 2]; }
          const d = Math.hypot(cx / 3 - p[0], cy / 3 - p[1], cz / 3 - p[2]);
          if (d < dmin) { dmin = d; melhor = t; }
        }
        if (melhor >= 0) this._escolhidasObj.push(this._faceMalha(indiceDe(this.prefFaces, melhor)));
      }
    }
  }

  // ---------- câmera
  enquadrar(nome = this.vista, animar = true) {
    this.vista = nome;
    const caixa = this.caixa || new THREE.Box3(new THREE.Vector3(-30, -30, 0), new THREE.Vector3(30, 30, 20));
    const tam = new THREE.Vector3(), centro = new THREE.Vector3();
    caixa.getSize(tam);
    caixa.getCenter(centro);
    const raio = Math.max(tam.length() / 2, 8);
    const fov = THREE.MathUtils.degToRad(this.camera.fov);
    const dist = (raio / Math.sin(fov / 2)) * 1.75 / Math.min(1, this.camera.aspect);
    const destino = centro.clone().addScaledVector(new THREE.Vector3(...DIRECOES[nome]).normalize(), dist);
    if (!animar) {
      this.camera.position.copy(destino);
      this.controles.target.copy(centro);
      this.controles.update();
      return;
    }
    this._anim = { t0: performance.now(), p0: this.camera.position.clone(), a0: this.controles.target.clone(), p1: destino, a1: centro };
  }

  _quadro() {
    if (this._anim) {
      const { t0, p0, a0, p1, a1 } = this._anim;
      const k = Math.min(1, (performance.now() - t0) / 320);
      const e = 1 - Math.pow(1 - k, 3);
      this.camera.position.lerpVectors(p0, p1, e);
      this.controles.target.lerpVectors(a0, a1, e);
      if (k >= 1) this._anim = null;
    }
    this.controles.update();
    this.renderer.render(this.cena, this.camera);
    if (!this.camera.quaternion.equals(this._ultimoQuat)) {
      this._ultimoQuat.copy(this.camera.quaternion);
      const inv = this.camera.quaternion.clone().invert();
      const itens = EIXOS.map((a) => ({ ...a, p: a.v.clone().applyQuaternion(inv) })).sort((a, b) => a.p.z - b.p.z);
      this.gizmo.innerHTML = itens.map(({ n, c, p }) => {
        const x = 32 + p.x * 18, y = 34 - p.y * 18, tx = 32 + p.x * 26, ty = 34 - p.y * 26;
        return `<line x1="32" y1="34" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" stroke="${c}" stroke-width="2" stroke-linecap="round"/>` +
          `<text x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" fill="${c}" font-size="10" font-family="JetBrains Mono, monospace" text-anchor="middle" dominant-baseline="middle">${n}</text>`;
      }).join('');
    }
  }

  _redimensionar() {
    const el = this.canvas.parentElement;
    const w = el.clientWidth, h = el.clientHeight;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }
}
