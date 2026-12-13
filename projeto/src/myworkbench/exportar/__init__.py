"""Exportadores: STEP (CAD editável), 3MF e STL (impressão), desenho 2D (DXF, SVG) e a malha para a vista web."""
from __future__ import annotations

from pathlib import Path

from build123d import GeomType, Mesher, export_step, export_stl

FORMATOS = {   # id: (nome, descrição, tipo MIME, grupo)
    "step": ("STEP", "CAD editável: SolidWorks, Fusion, FreeCAD", "application/step", "3D"),
    "3mf": ("3MF", "Fatiador, com unidades", "model/3mf", "3D"),
    "stl": ("STL", "Qualquer impressora", "model/stl", "3D"),
    "dxf": ("DXF", "Três vistas 1:1, para corte a laser e CNC", "image/vnd.dxf", "Desenho 2D"),
    "svg": ("SVG", "Três vistas 1:1, para imprimir ou documentar", "image/svg+xml", "Desenho 2D"),
}
NO_LUGAR = {"step", "dxf", "svg"}      # saem na posição do modelo; os de impressão saem já deitados na mesa

TOL_IMPRESSAO = 0.01     # mm de desvio máximo da malha de impressão
ANG_IMPRESSAO = 0.1      # rad


def exportar(peca, formato: str, caminho: str | Path, nome: str = "peca", titulo: str | None = None) -> Path:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if formato in ("dxf", "svg"):
        from .desenho import exportar_desenho
        exportar_desenho(peca, formato, caminho, titulo or nome)
        ok = caminho.exists()
    elif formato == "step":
        peca.label = nome
        ok = export_step(peca, str(caminho))
    elif formato == "stl":
        ok = export_stl(peca, str(caminho), tolerance=TOL_IMPRESSAO, angular_tolerance=ANG_IMPRESSAO)
    elif formato == "3mf":
        m = Mesher()
        m.add_shape(peca, linear_deflection=TOL_IMPRESSAO, angular_deflection=ANG_IMPRESSAO, part_number=nome)
        m.write(str(caminho))
        ok = caminho.exists()
    else:
        raise ValueError(f"Formato desconhecido: {formato}. Opções: {', '.join(FORMATOS)}")
    if not ok:
        raise RuntimeError(f"Falha ao exportar {formato.upper()} para {caminho}")
    return caminho


def malha_web(peca, tolerancia: float = 0.03, angular: float = 0.25) -> dict:
    """Triângulos por face (normais nítidas nas arestas) e as arestas como segmentos.

    Coordenadas em mm, Z para cima. Arrays planos para o three.js.
    """
    posicoes: list[float] = []
    indices: list[int] = []
    faces_n: list[int] = []          # triângulos de cada face, na ordem (para saber qual face foi clicada)
    faces_info: list[dict] = []      # tipo, área e raio (cilindro/esfera): usado pela ferramenta de medir
    for face in peca.faces():
        faces_info.append(_info_face(face))
        verts, tris = face.tessellate(tolerancia, angular)
        base = len(posicoes) // 3
        for v in verts:
            posicoes += [round(v.X, 4), round(v.Y, 4), round(v.Z, 4)]
        for t in tris:
            indices += [base + t[0], base + t[1], base + t[2]]
        faces_n.append(len(tris))

    arestas: list[float] = []
    arestas_n: list[int] = []        # segmentos de cada aresta, na ordem
    arestas_meio: list[float] = []   # ponto do meio de cada aresta: é a referência guardada no filete/chanfro
    arestas_info: list[dict] = []
    # costuras (a emenda de cilindros, cones e esferas) não são arestas de verdade: os CADs não as mostram
    from OCP.BRep import BRep_Tool
    costuras = {hash(e) for f in peca.faces() for e in f.edges() if BRep_Tool.IsClosed_s(e.wrapped, f.wrapped)}
    for e in peca.edges():
        if hash(e) in costuras:
            continue
        info = {"t": _TIPOS_ARESTA.get(e.geom_type, "curva"), "c": round(e.length, 4)}
        if e.geom_type == GeomType.CIRCLE:
            try:
                info["r"] = round(e.radius, 4)
                o = e.arc_center
                info["o"] = [round(o.X, 4), round(o.Y, 4), round(o.Z, 4)]
            except Exception:
                pass
        arestas_info.append(info)
        n = 1 if e.geom_type == GeomType.LINE else max(8, min(96, int(e.length / 0.6)))
        pts = [e @ (i / n) for i in range(n + 1)]
        for a, b in zip(pts, pts[1:]):
            arestas += [round(a.X, 4), round(a.Y, 4), round(a.Z, 4), round(b.X, 4), round(b.Y, 4), round(b.Z, 4)]
        arestas_n.append(n)
        m = e @ 0.5
        arestas_meio += [round(m.X, 4), round(m.Y, 4), round(m.Z, 4)]
    return {"posicoes": posicoes, "indices": indices, "faces_n": faces_n, "faces_info": faces_info,
            "arestas": arestas, "arestas_n": arestas_n, "arestas_meio": arestas_meio, "arestas_info": arestas_info}


_TIPOS_FACE = {GeomType.PLANE: "plano", GeomType.CYLINDER: "cilindro", GeomType.CONE: "cone",
               GeomType.SPHERE: "esfera", GeomType.TORUS: "toro"}
_TIPOS_ARESTA = {GeomType.LINE: "reta", GeomType.CIRCLE: "círculo", GeomType.ELLIPSE: "elipse"}


def _info_face(face) -> dict:
    info = {"t": _TIPOS_FACE.get(face.geom_type, "curva"), "a": round(face.area, 3)}
    if face.geom_type in (GeomType.CYLINDER, GeomType.SPHERE):
        try:
            info["r"] = round(face.radius, 4)
        except Exception:
            pass
    return info
