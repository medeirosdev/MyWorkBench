// Ícones de traço (24 × 24), na cor do texto.
const P = {
  selecionar: 'M6 3.5l12 7-5.2 1.6L10.5 18z',
  caixa: 'M12 3l8 4.5v9L12 21l-8-4.5v-9z M12 12l8-4.5 M12 12v9 M12 12L4 7.5',
  cilindro: 'M5 6c0-1.7 3.1-3 7-3s7 1.3 7 3-3.1 3-7 3-7-1.3-7-3z M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6',
  cone: 'M12 3L5 17.5c0 1.9 3.1 3.5 7 3.5s7-1.6 7-3.5z M5 17.5c0-1.4 3.1-2.5 7-2.5s7 1.1 7 2.5',
  esfera: 'M12 3a9 9 0 100 18 9 9 0 000-18z M3 12c0 1.7 4 3 9 3s9-1.3 9-3',
  peca: 'M4 4h7v7H4z M13 4h7v7h-7z M4 13h7v7H4z M13 13h7v7h-7z',
  furo: 'M4 4h16v16H4z M12 8.5a3.5 3.5 0 100 7 3.5 3.5 0 000-7z',
  rasgo: 'M3 5h18v14H3z M9 9.5h6a2.5 2.5 0 010 5H9a2.5 2.5 0 010-5z',
  texto: 'M5 6h14 M12 6v13 M9 19h6',
  filete: 'M4 20v-8a8 8 0 018-8h8',
  chanfro: 'M4 20v-9l7-7h9',
  casca: 'M4 7l8-4 8 4v10l-8 4-8-4z M8.5 9.2l3.5-1.7 3.5 1.7v5.6l-3.5 1.7-3.5-1.7z',
  espelhar: 'M12 3v2 M12 8v2 M12 13v2 M12 18v3 M9 7L4 12l5 5z M15 7l5 5-5 5z',
  padrao: 'M3 9.5h5v5H3z M9.5 9.5h5v5h-5z M16 9.5h5v5h-5z',
  mover: 'M12 3v18 M3 12h18 M9 6l3-3 3 3 M9 18l3 3 3-3 M6 9l-3 3 3 3 M18 9l3 3-3 3',
  olho: 'M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12z M12 9.2a2.8 2.8 0 100 5.6 2.8 2.8 0 000-5.6z',
  olho_fechado: 'M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12z M4 4l16 16',
  lixo: 'M4 7h16 M9.5 7V4.5h5V7 M6.5 7l1 13h9l1-13',
  desfazer: 'M9 14L4 9l5-5 M4 9h10.5a5.5 5.5 0 010 11H11',
  refazer: 'M15 14l5-5-5-5 M20 9H9.5a5.5 5.5 0 000 11H13',
  seta: 'M3 4.5L6 7.5 9 4.5',
  mais: 'M12 5v14 M5 12h14',
  regua: 'M3 15.5L15.5 3 21 8.5 8.5 21z M7 11.5l2 2 M9.5 9l1.5 1.5 M12 6.5l2 2 M14.5 4l1 1',
  corte: 'M12 3l8 4.5v9L12 21l-8-4.5v-9z M3 12h18',
  raiox: 'M12 3l8 4.5v9L12 21l-8-4.5v-9z M12 12l8-4.5 M12 12v9 M12 12L4 7.5 M12 3v9',
  inverter: 'M7 4v16 M4 7l3-3 3 3 M17 20V4 M14 17l3 3 3-3',
  importar: 'M12 3v11 M7.5 9.5L12 14l4.5-4.5 M4 15v4h16v-4',
  anexo: 'M20 11.5l-7.8 7.8a5 5 0 01-7.1-7.1l8.5-8.5a3.3 3.3 0 014.7 4.7l-8.5 8.5a1.7 1.7 0 01-2.4-2.4l7.8-7.8',
  duplicar: 'M8 8h12v12H8z M4 16V4h12',
  ajuda: 'M12 21a9 9 0 100-18 9 9 0 000 18z M9.5 9.5a2.5 2.5 0 114 2c-.8.6-1.5 1-1.5 2 M12 17h.01',
  regular: 'M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z',
  oblongo: 'M8 7h8a5 5 0 010 10H8A5 5 0 018 7z',
  esboco: 'M4 20h4L19 9l-4-4L4 16z M13.5 6.5l4 4 M4 20l16 0',
  linha: 'M5 19L19 5 M3.5 17.5h3v3h-3z M17.5 3.5h3v3h-3z',
  retangulo: 'M4 6h16v12H4z',
  circulo: 'M12 4a8 8 0 100 16 8 8 0 000-16z M12 11.2v1.6',
};

export function icone(nome, tam = 18) {
  const d = P[nome] || P.caixa;
  return `<svg width="${tam}" height="${tam}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>`;
}
