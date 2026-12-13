// Vista 3D: peça clara com arestas escuras sobre a mesa, Z para cima.
import * as THREE from './vendor/three.module.js';
import { OrbitControls } from './vendor/OrbitControls.js';

const DIRECOES = {
  iso: [1, -1.1, 0.85],
  frente: [0, -1, 0],
  topo: [0, -0.0001, 1],
  lado: [1, 0, 0],
};

const EIXOS = [
  { n: 'X', v: new THREE.Vector3(1, 0, 0), c: '#F2706B' },
  { n: 'Y', v: new THREE.Vector3(0, 1, 0), c: '#5FD08F' },
  { n: 'Z', v: new THREE.Vector3(0, 0, 1), c: '#6AA8FF' },
];

export class Vista {
  constructor(canvas, gizmo, mesa = [220, 220]) {
    this.canvas = canvas;
    this.gizmo = gizmo;
    this.vista = 'iso';
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setClearColor(0x101114);

    this.cena = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(28, 1, 0.5, 20000);
    this.camera.up.set(0, 0, 1);
    this.cena.add(this.camera);

    this.cena.add(new THREE.HemisphereLight(0xffffff, 0x30333a, 1.5).translateZ(1));
    const chave = new THREE.DirectionalLight(0xffffff, 1.9);
    chave.position.set(-0.6, 0.9, 1);           // relativa à câmera: luz de cima à esquerda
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

    this.materialPeca = new THREE.MeshStandardMaterial({
      color: 0xd9dde3, roughness: 0.55, metalness: 0.0,
      polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1,
    });
    this.materialAresta = new THREE.LineBasicMaterial({ color: 0x0b0c0e });

    this._anim = null;
    this._ultimoQuat = new THREE.Quaternion(2, 0, 0, 0);
    new ResizeObserver(() => this._redimensionar()).observe(canvas.parentElement);
    this._redimensionar();
    this.camera.position.set(120, -130, 100);
    this.renderer.setAnimationLoop(() => this._quadro());
  }

  _mesa([mx, my]) {
    const g = new THREE.Group();
    const passo = 10;
    const fino = [], forte = [];
    for (let x = -mx / 2; x <= mx / 2 + 1e-6; x += passo) (Math.abs(x) < 1e-6 ? forte : fino).push(x, -my / 2, 0, x, my / 2, 0);
    for (let y = -my / 2; y <= my / 2 + 1e-6; y += passo) (Math.abs(y) < 1e-6 ? forte : fino).push(-mx / 2, y, 0, mx / 2, y, 0);
    const linhas = (arr, cor) => {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(arr, 3));
      return new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color: cor }));
    };
    g.add(linhas(fino, 0x1b1d21), linhas(forte, 0x2a2d33));
    const borda = [-mx / 2, -my / 2, 0, mx / 2, -my / 2, 0, mx / 2, -my / 2, 0, mx / 2, my / 2, 0,
      mx / 2, my / 2, 0, -mx / 2, my / 2, 0, -mx / 2, my / 2, 0, -mx / 2, -my / 2, 0];
    g.add(linhas(borda, 0x33363c));
    g.position.z = -0.02;
    return g;
  }

  definirMalha(malha, { reenquadrar = false } = {}) {
    for (const filho of [...this.grupo.children]) {
      filho.geometry.dispose();
      this.grupo.remove(filho);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(malha.posicoes, 3));
    geo.setIndex(malha.indices);
    geo.computeVertexNormals();
    const arestas = new THREE.BufferGeometry();
    arestas.setAttribute('position', new THREE.Float32BufferAttribute(malha.arestas, 3));
    this.grupo.add(new THREE.Mesh(geo, this.materialPeca), new THREE.LineSegments(arestas, this.materialAresta));

    geo.computeBoundingBox();
    const bb = geo.boundingBox;
    this.grupo.position.set(-(bb.min.x + bb.max.x) / 2, -(bb.min.y + bb.max.y) / 2, -bb.min.z);
    this.caixa = bb;
    if (reenquadrar) this.enquadrar(this.vista, false);
  }

  enquadrar(nome = this.vista, animar = true) {
    this.vista = nome;
    if (!this.caixa) return;
    const tam = new THREE.Vector3();
    this.caixa.getSize(tam);
    const raio = Math.max(tam.length() / 2, 5);
    const alvo = new THREE.Vector3(0, 0, tam.z / 2);
    const fov = THREE.MathUtils.degToRad(this.camera.fov);
    const ajuste = Math.min(1, this.camera.aspect);
    const dist = (raio / Math.sin(fov / 2)) * 1.75 / ajuste;
    const dir = new THREE.Vector3(...DIRECOES[nome]).normalize();
    const destino = alvo.clone().addScaledVector(dir, dist);
    if (!animar) {
      this.camera.position.copy(destino);
      this.controles.target.copy(alvo);
      this.controles.update();
      return;
    }
    this._anim = { t0: performance.now(), p0: this.camera.position.clone(), a0: this.controles.target.clone(), p1: destino, a1: alvo };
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
      this._desenharGizmo();
    }
  }

  _desenharGizmo() {
    const inv = this.camera.quaternion.clone().invert();
    const itens = EIXOS.map((a) => ({ ...a, p: a.v.clone().applyQuaternion(inv) })).sort((a, b) => a.p.z - b.p.z);
    this.gizmo.innerHTML = itens.map(({ n, c, p }) => {
      const x = 32 + p.x * 18, y = 34 - p.y * 18, tx = 32 + p.x * 26, ty = 34 - p.y * 26;
      return `<line x1="32" y1="34" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" stroke="${c}" stroke-width="2" stroke-linecap="round"/>` +
        `<text x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" fill="${c}" font-size="10" font-family="JetBrains Mono, monospace" text-anchor="middle" dominant-baseline="middle">${n}</text>`;
    }).join('');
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
