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
    this.modo = null;               // null | 'ponto' | 'face' | 'arestas' | 'faces' | 'esboco' | 'medir'
    this.aoEscolher = () => {};
    this.aoMoverEsboco = () => {};
    this.aoClicarEsboco = () => {};
    this.aoMedir = () => {};
    this.esb = null;                // estado do modo esboço
    this.escolhidas = [];           // pontos (arestas ou faces) já escolhidos, para destacar

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
    this.renderer.localClippingEnabled = true;
    this.corte = null;              // {eixo, pos, inverter}
    this.planosCorte = [];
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
    // o lado de dentro da peça, visível só quando há corte: aparece em brasa escura, como a face cortada
    this.matVerso = new THREE.MeshBasicMaterial({ color: 0x9a4a1f, side: THREE.BackSide });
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
    for (const f of [...this.grupo.children]) { f.geometry.dispose(); this.grupo.remove(f); }   // dispose repetido é inócuo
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
      this.objVerso = new THREE.Mesh(geo, this.matVerso);
      this.objVerso.visible = !!this.corte;
      this.grupo.add(this.objPeca, this.objVerso, this.objArestas);
      this.caixa = geo.boundingBox;
      this.prefFaces = prefixos(malha.faces_n);
      this.prefArestas = prefixos(malha.arestas_n);
      this._vertices = null;
    } else {
      this.objPeca = this.objArestas = this.objVerso = null;
    }
    this._desenharEscolhidas();
    if (reenquadrar) this.enquadrar(this.vista, false);
  }

  definirModo(modo, escolhidas = []) {
    if (this.esb) this.encerrarEsboco();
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
      const hit = this.raio.intersectObject(this.objArestas).find((h) => this._visivel(h.point));
      if (!hit) return null;
      const aresta = indiceDe(this.prefArestas, Math.floor(hit.index / 2));
      const m = this.malha.arestas_meio;
      return { tipo: 'aresta', aresta, ponto: [m[aresta * 3], m[aresta * 3 + 1], m[aresta * 3 + 2]] };
    }
    const hit = this.objPeca ? this.raio.intersectObject(this.objPeca).find((h) => this._visivel(h.point)) : null;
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
    if (this.modo === 'medir') {
      this._limparHover();
      const a = this._alvoMedida(e);
      if (!a) return;
      if (a.aresta !== undefined) this._hoverAresta = this._linhasAresta(a.aresta, 0.7);
      else if (a.face !== undefined) this._hoverFace = this._faceMalha(a.face);
      this._marcar(a.ponto, a.normal);
      return;
    }
    if (this.modo === 'esboco') {
      const uv = this._uvDoEvento(e);
      if (!uv) return;
      const p = this._encaixarEsboco(uv[0], uv[1]);
      this.esb.ultimo = p;
      this._cursorEsboco(p);
      this.aoMoverEsboco(p);
      return;
    }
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
    if (this.modo === 'medir') {
      const a = this._alvoMedida(e);
      if (a) this.aoMedir(a);
      return;
    }
    if (this.modo === 'esboco') {
      const uv = this._uvDoEvento(e);
      if (uv) this.aoClicarEsboco(this._encaixarEsboco(uv[0], uv[1]));
      return;
    }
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

  // ---------- corte, raio-X e medida
  _visivel(p) {
    return this.planosCorte.every((pl) => pl.distanceToPoint(p) >= -1e-6);
  }

  definirCorte(corte) {
    this.corte = corte;
    this.planosCorte = [];
    if (corte) {
      const n = new THREE.Vector3(...{ X: [-1, 0, 0], Y: [0, -1, 0], Z: [0, 0, -1] }[corte.eixo]);
      if (corte.inverter) n.negate();
      this.planosCorte = [new THREE.Plane(n, corte.inverter ? -corte.pos : corte.pos)];
    }
    for (const m of [this.matPeca, this.matAresta, this.matVerso, this.matFace]) {
      m.clippingPlanes = this.planosCorte;
      m.needsUpdate = true;
    }
    if (this.objVerso) this.objVerso.visible = !!corte;
  }

  definirRaioX(ligado) {
    this.matPeca.transparent = ligado;
    this.matPeca.opacity = ligado ? 0.28 : 1;
    this.matPeca.depthWrite = !ligado;
    this.matPeca.needsUpdate = true;
  }

  _marcar(ponto, normal) {
    const n = new THREE.Vector3(...(normal || [0, 0, 1]));
    if (n.lengthSq() < 1e-9) n.set(0, 0, 1);
    n.normalize();
    this.marcador.position.set(...ponto).addScaledVector(n, 0.05);
    this.marcador.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), n);
    const s = this.camera.position.distanceTo(this.controles.target) / 220;
    this.marcador.scale.setScalar(Math.max(0.4, s));
    this.marcador.visible = true;
  }

  // vértice (perto do cursor) > aresta (círculo vale pelo centro) > face
  _alvoMedida(e) {
    if (!this.malha) return null;
    const r = this.canvas.getBoundingClientRect();
    const mx = e.clientX - r.left, my = e.clientY - r.top;
    const ndc = new THREE.Vector2((mx / r.width) * 2 - 1, -(my / r.height) * 2 + 1);
    this.raio.setFromCamera(ndc, this.camera);
    const faceHit = this.objPeca ? this.raio.intersectObject(this.objPeca).find((h) => this._visivel(h.point)) : null;
    const prof = faceHit ? faceHit.distance : Infinity;
    // vértices
    if (!this._vertices) {
      const a = this.malha.arestas, pf = this.prefArestas, vs = [];
      for (let i = 0; i < pf.length - 1; i++) {
        const ini = pf[i] * 6, fim = (pf[i + 1] - 1) * 6 + 3;
        const p0 = [a[ini], a[ini + 1], a[ini + 2]], p1 = [a[fim], a[fim + 1], a[fim + 2]];
        // aresta fechada (círculo inteiro): o "vértice" é só a emenda, não um canto de verdade
        if (Math.abs(p0[0] - p1[0]) + Math.abs(p0[1] - p1[1]) + Math.abs(p0[2] - p1[2]) < 1e-6) continue;
        vs.push(p0, p1);
      }
      const unicos = [];
      for (const v of vs) if (!unicos.some((u) => Math.abs(u[0] - v[0]) + Math.abs(u[1] - v[1]) + Math.abs(u[2] - v[2]) < 1e-4)) unicos.push(v);
      this._vertices = unicos;
    }
    let melhor = null, dmin = 10;
    const p = new THREE.Vector3();
    for (const v of this._vertices) {
      p.set(...v);
      if (!this._visivel(p)) continue;
      const dist = this.camera.position.distanceTo(p);
      if (dist > prof + 0.5) continue;                    // atrás da superfície
      p.project(this.camera);
      const d = Math.hypot(((p.x + 1) / 2) * r.width - mx, ((1 - p.y) / 2) * r.height - my);
      if (d < dmin) { dmin = d; melhor = v; }
    }
    if (melhor) return { tipo: 'vertice', ponto: melhor, normal: faceHit?.face.normal.toArray(), rotulo: 'vértice' };
    // arestas
    this.raio.params.Line.threshold = this.camera.position.distanceTo(this.controles.target) * 0.006;
    const ah = this.raio.intersectObject(this.objArestas).find((h) => this._visivel(h.point) && h.distance <= prof + 0.5);
    if (ah) {
      const i = indiceDe(this.prefArestas, Math.floor(ah.index / 2));
      const info = this.malha.arestas_info?.[i] || {};
      if (info.t === 'círculo' && info.o) return { tipo: 'aresta', aresta: i, ponto: info.o, info, normal: faceHit?.face.normal.toArray() };
      return { tipo: 'aresta', aresta: i, ponto: ah.point.toArray(), info, normal: faceHit?.face.normal.toArray() };
    }
    if (faceHit) {
      const f = indiceDe(this.prefFaces, faceHit.faceIndex);
      return { tipo: 'face', face: f, ponto: faceHit.point.toArray(), normal: faceHit.face.normal.toArray(), info: this.malha.faces_info?.[f] || {} };
    }
    return null;
  }

  desenharMedida(pontos) {
    if (this._medida) { this._medida.traverse((o) => o.geometry?.dispose()); this.cena.remove(this._medida); this._medida = null; }
    if (!pontos?.length) return;
    const g = new THREE.Group();
    const mat = new THREE.MeshBasicMaterial({ color: BRASA, depthTest: false });
    const s = Math.max(0.25, this.camera.position.distanceTo(this.controles.target) / 300);
    for (const q of pontos) {
      const m = new THREE.Mesh(new THREE.SphereGeometry(s, 16, 12), mat);
      m.position.set(...q);
      m.renderOrder = 12;
      g.add(m);
    }
    if (pontos.length === 2) {
      const geo = new THREE.BufferGeometry().setFromPoints(pontos.map((q) => new THREE.Vector3(...q)));
      const l = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: BRASA, depthTest: false }));
      l.renderOrder = 12;
      g.add(l);
    }
    this._medida = g;
    this.cena.add(g);
  }

  // imagem da vista atual (miniatura do modelo)
  miniatura(tam = 160) {
    const c = document.createElement('canvas');
    c.width = tam; c.height = Math.round(tam * 0.75);
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#101114';
    ctx.fillRect(0, 0, c.width, c.height);
    const src = this.renderer.domElement;
    const k = Math.min(src.width / c.width, src.height / c.height);
    const w = c.width * k, h = c.height * k;
    ctx.drawImage(src, (src.width - w) / 2, (src.height - h) / 2, w, h, 0, 0, c.width, c.height);
    return c.toDataURL('image/webp', 0.8);
  }

  // ---------- esboço 2D: desenho no plano local (u, v) de uma operação
  iniciarEsboco({ origem, rot }, { passo = 1 } = {}) {
    const voltar = this.esb?.voltar || { p: this.camera.position.clone(), a: this.controles.target.clone() };
    if (this.esb) this.encerrarEsboco(false);
    this._limparHover();
    const D = Math.PI / 180;
    const m = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(rot[0] * D, rot[1] * D, rot[2] * D, 'XYZ'));
    const ex = new THREE.Vector3(), ey = new THREE.Vector3(), n = new THREE.Vector3();
    m.extractBasis(ex, ey, n);
    m.setPosition(...origem);
    const o = new THREE.Vector3(...origem);
    const grupo = new THREE.Group();
    grupo.matrixAutoUpdate = false;
    grupo.matrix.makeTranslation(n.x * 0.03, n.y * 0.03, n.z * 0.03).multiply(m);  // um fio acima da face
    this.cena.add(grupo);
    this.esb = { m, inv: m.clone().invert(), n, ey, o, grupo, passo, pontos: [], ancora: null, ultimo: null,
      plano: new THREE.Plane().setFromNormalAndCoplanarPoint(n, o), formas: null, cursor: null, grade: null,
      voltar };
    this._gradeEsboco();
    this.modo = 'esboco';
    this.canvas.style.cursor = 'crosshair';
    this.controles.enableRotate = false;
    this.camera.up.copy(ey);
    this._olharEsboco();
  }

  _olharEsboco() {
    const e = this.esb;
    let raio = 40;
    if (this.caixa) { const t = new THREE.Vector3(); this.caixa.getSize(t); raio = Math.max(raio, t.length() / 2); }
    const fov = THREE.MathUtils.degToRad(this.camera.fov);
    const dist = (raio / Math.sin(fov / 2)) * 1.3 / Math.min(1, this.camera.aspect);
    this._anim = { t0: performance.now(), p0: this.camera.position.clone(), a0: this.controles.target.clone(),
      p1: e.o.clone().addScaledVector(e.n, dist), a1: e.o.clone() };
  }

  encerrarEsboco(animar = true) {
    const e = this.esb;
    if (!e) return;
    e.grupo.traverse((o) => { o.geometry?.dispose(); });
    this.cena.remove(e.grupo);
    this.esb = null;
    this.modo = null;
    this.canvas.style.cursor = '';
    this.controles.enableRotate = true;
    this.camera.up.set(0, 0, 1);
    if (animar) this._anim = { t0: performance.now(), p0: this.camera.position.clone(), a0: this.controles.target.clone(), p1: e.voltar.p, a1: e.voltar.a };
  }

  definirPassoEsboco(passo) {
    if (!this.esb) return;
    this.esb.passo = passo;
    this._gradeEsboco();
  }

  _mmPorPx() {
    const dist = this.camera.position.distanceTo(this.controles.target);
    return (2 * dist * Math.tan(THREE.MathUtils.degToRad(this.camera.fov) / 2)) / (this.canvas.clientHeight || 1);
  }

  _uvDoEvento(e) {
    const r = this.canvas.getBoundingClientRect();
    const ndc = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    this.raio.setFromCamera(ndc, this.camera);
    const p = new THREE.Vector3();
    if (!this.raio.ray.intersectPlane(this.esb.plano, p)) return null;
    p.applyMatrix4(this.esb.inv);
    return [p.x, p.y];
  }

  _encaixarEsboco(u, v) {
    const e = this.esb, k = this._mmPorPx();
    const arred = (x) => Math.round(x * 1e4) / 1e4;
    let melhor = null, dmin = 9 * k;
    for (const q of e.pontos) {
      const d = Math.hypot(q[0] - u, q[1] - v);
      if (d < dmin) { dmin = d; melhor = q; }
    }
    if (melhor) return { u: melhor[0], v: melhor[1], encaixe: 'ponto' };
    const s = e.passo;
    let gu = Math.round(u / s) * s, gv = Math.round(v / s) * s, encaixe = 'grade';
    if (e.ancora) {
      if (Math.abs(v - e.ancora[1]) < 7 * k) { gv = e.ancora[1]; encaixe = 'horizontal'; }
      else if (Math.abs(u - e.ancora[0]) < 7 * k) { gu = e.ancora[0]; encaixe = 'vertical'; }
    }
    return { u: arred(gu), v: arred(gv), encaixe };
  }

  _linhas2d(arr, cor, opacidade = 1, fechado = false, sobre = true) {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(arr.flatMap(([u, v]) => [u, v, 0]), 3));
    // transparentes vão para a última passada: o desenho fica por cima da grade
    const mat = new THREE.LineBasicMaterial({ color: cor, transparent: true, opacity: opacidade, depthTest: !sobre, depthWrite: false });
    const l = fechado ? new THREE.LineLoop(geo, mat) : new THREE.Line(geo, mat);
    l.renderOrder = sobre ? 8 : 1;
    return l;
  }

  _gradeEsboco() {
    const e = this.esb;
    if (e.grade) { e.grade.traverse((o) => o.geometry?.dispose()); e.grupo.remove(e.grade); }
    let R = 120;
    if (this.caixa) { const t = new THREE.Vector3(); this.caixa.getSize(t); R = Math.max(R, Math.ceil(t.length() / 10) * 10 + 40); }
    const fino = e.passo >= 5 ? e.passo * 2 : 5, forte = fino * 5;
    const f = [], g = [];
    for (let x = -R; x <= R + 1e-6; x += fino) {
      const alvo = Math.abs(x % forte) < 1e-6 ? g : f;
      alvo.push(x, -R, 0, x, R, 0, -R, x, 0, R, x, 0);
    }
    const seg = (arr, cor) => {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(arr, 3));
      return new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color: cor, depthWrite: false }));
    };
    e.grade = new THREE.Group();
    e.grade.add(seg(f, 0x1f2227), seg(g, 0x2c3036));
    e.grade.add(this._linhas2d([[-R, 0], [R, 0]], 0xf2706b, 0.55, false, false));   // eixo U
    e.grade.add(this._linhas2d([[0, -R], [0, R]], 0x5fd08f, 0.55, false, false));   // eixo V
    e.grupo.add(e.grade);
  }

  _cursorEsboco(p) {
    const e = this.esb;
    if (e.cursor) { e.cursor.geometry.dispose(); e.grupo.remove(e.cursor); }
    const s = 6 * this._mmPorPx();
    const c = p.encaixe === 'ponto' ? 0xffffff : BRASA;
    const arr = p.encaixe === 'ponto'
      ? [[p.u - s, p.v - s], [p.u + s, p.v - s], [p.u + s, p.v + s], [p.u - s, p.v + s], [p.u - s, p.v - s]]
      : [[p.u - s, p.v], [p.u + s, p.v], [p.u, p.v], [p.u, p.v - s], [p.u, p.v + s]];
    e.cursor = this._linhas2d(arr, c);
    e.grupo.add(e.cursor);
  }

  static contorno(pf) {
    const D = Math.PI / 180;
    if (pf.tipo === 'regular') {
      const n = Math.max(3, Math.min(64, Math.round(pf.lados || 6))), r = (pf.diametro || 0) / 2, g = (pf.giro || 0) * D;
      return Array.from({ length: n }, (_, k) => [pf.u + r * Math.cos(g + (k * 2 * Math.PI) / n), pf.v + r * Math.sin(g + (k * 2 * Math.PI) / n)]);
    }
    if (pf.tipo === 'oblongo') {
      const L = (pf.comprimento || 0) / 2, r = (pf.largura || 0) / 2, g = (pf.giro || 0) * D;
      const c = Math.cos(g), s = Math.sin(g), pts = [];
      for (const [lado, a0] of [[1, -90], [-1, 90]]) {
        for (let i = 0; i <= 16; i++) {
          const a = (a0 + (i / 16) * 180) * D, x = lado * L + r * Math.cos(a), y = r * Math.sin(a);
          pts.push([pf.u + x * c - y * s, pf.v + x * s + y * c]);
        }
      }
      return pts;
    }
    if (pf.tipo === 'circulo') {
      const r = pf.diametro / 2;
      return Array.from({ length: 72 }, (_, i) => [pf.u + r * Math.cos((i / 72) * 2 * Math.PI), pf.v + r * Math.sin((i / 72) * 2 * Math.PI)]);
    }
    if (pf.tipo === 'retangulo') {
      const w = pf.largura / 2, h = pf.altura / 2, r = Math.min(pf.raio || 0, Math.min(w, h) * 0.999);
      if (r <= 0) return [[pf.u - w, pf.v - h], [pf.u + w, pf.v - h], [pf.u + w, pf.v + h], [pf.u - w, pf.v + h]];
      const pts = [];
      for (const [cx, cy, a0] of [[w - r, -h + r, -90], [w - r, h - r, 0], [-w + r, h - r, 90], [-w + r, -h + r, 180]]) {
        for (let i = 0; i <= 8; i++) {
          const a = ((a0 + (i / 8) * 90) * Math.PI) / 180;
          pts.push([pf.u + cx + r * Math.cos(a), pf.v + cy + r * Math.sin(a)]);
        }
      }
      return pts;
    }
    return (pf.pontos || []).map(([u, v]) => [u, v]);
  }

  desenharEsboco(perfis, { sel = -1, provisorio = null } = {}) {
    const e = this.esb;
    if (!e) return;
    if (e.formas) { e.formas.traverse((o) => o.geometry?.dispose()); e.grupo.remove(e.formas); }
    e.formas = new THREE.Group();
    // laranja nos dois fundos (mesa escura e face clara); o perfil escolhido ganha preenchimento mais forte
    const preenche = (forte) => new THREE.MeshBasicMaterial({ color: BRASA, transparent: true, opacity: forte ? 0.34 : 0.16,
      depthTest: false, side: THREE.DoubleSide });
    perfis.forEach((pf, i) => {
      const pts = Vista.contorno(pf);
      if (pts.length < 2) return;
      if (pts.length >= 3) {
        const m = new THREE.Mesh(new THREE.ShapeGeometry(new THREE.Shape(pts.map(([u, v]) => new THREE.Vector2(u, v)))), preenche(i === sel));
        m.renderOrder = 7;
        e.formas.add(m);
      }
      e.formas.add(this._linhas2d(pts, BRASA, 1, true));
    });
    if (provisorio && provisorio.length >= 2) e.formas.add(this._linhas2d(provisorio, BRASA, 1, false));
    e.grupo.add(e.formas);
  }

  // ---------- câmera
  enquadrar(nome = this.vista, animar = true) {
    if (this.esb) { this._olharEsboco(); return; }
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
